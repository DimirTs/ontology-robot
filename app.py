# -*- coding: utf-8 -*-
import os
import re
from flask import Flask, render_template, request
from rdflib import Graph, Namespace, Literal, URIRef
from rdflib.namespace import RDF, RDFS, OWL, XSD

app = Flask(__name__)

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
ONTO_PATH = os.path.join(BASE_DIR, "ontology", "robot_game.owl")

NS = Namespace("http://robot-game.org/ontology#")
PREFIXES = """PREFIX rg: <http://robot-game.org/ontology#>
PREFIX rdf: <http://www.w3.org/1999/02/22-rdf-syntax-ns#>
PREFIX rdfs: <http://www.w3.org/2000/01/rdf-schema#>
PREFIX xsd: <http://www.w3.org/2001/XMLSchema#>
"""

GRAPH = Graph()
GRAPH.parse(ONTO_PATH, format="xml")
GRAPH.bind("rg", NS)
GRAPH.bind("owl", OWL)
GRAPH.bind("rdfs", RDFS)
GRAPH.bind("rdf", RDF)
GRAPH.bind("xsd", XSD)

VAR_LABELS = {
    "robot": "Робот", "label": "Название", "health": "Здоровье",
    "energy": "Энергия", "enemy": "Противник", "threat": "Уровень угрозы",
    "rule": "Правило", "priority": "Приоритет", "action": "Действие",
    "weapon": "Оружие", "damage": "Урон", "range": "Дальность",
    "level": "Уровень", "entity": "Объект", "skill": "Навык",
    "skillLevel": "Уровень навыка", "required": "Требуется",
    "forbidden": "Запрещено",
}

TRANSLIT_MAP = {
    'а': 'a', 'б': 'b', 'в': 'v', 'г': 'g', 'д': 'd', 'е': 'e', 'ё': 'yo',
    'ж': 'zh', 'з': 'z', 'и': 'i', 'й': 'y', 'к': 'k', 'л': 'l', 'м': 'm',
    'н': 'n', 'о': 'o', 'п': 'p', 'р': 'r', 'с': 's', 'т': 't', 'у': 'u',
    'ф': 'f', 'х': 'kh', 'ц': 'ts', 'ч': 'ch', 'ш': 'sh', 'щ': 'shch',
    'ъ': '', 'ы': 'y', 'ь': '', 'э': 'e', 'ю': 'yu', 'я': 'ya',
    'А': 'A', 'Б': 'B', 'В': 'V', 'Г': 'G', 'Д': 'D', 'Е': 'E', 'Ё': 'Yo',
    'Ж': 'Zh', 'З': 'Z', 'И': 'I', 'Й': 'Y', 'К': 'K', 'Л': 'L', 'М': 'M',
    'Н': 'N', 'О': 'O', 'П': 'P', 'Р': 'R', 'С': 'S', 'Т': 'T', 'У': 'U',
    'Ф': 'F', 'Х': 'Kh', 'Ц': 'Ts', 'Ч': 'Ch', 'Ш': 'Sh', 'Щ': 'Shch',
    'Ъ': '', 'Ы': 'Y', 'Ь': '', 'Э': 'E', 'Ю': 'Yu', 'Я': 'Ya',
}


def slugify(text):
    s = ''.join(TRANSLIT_MAP.get(c, c) for c in text)
    s = re.sub(r'[^A-Za-z0-9]+', '_', s)
    s = re.sub(r'_+', '_', s).strip('_')
    return s or 'Robot'


def save_ontology():
    GRAPH.serialize(destination=ONTO_PATH, format="xml", encoding="utf-8")


def label_of(uri):
    for lbl in GRAPH.objects(uri, RDFS.label):
        return str(lbl)
    return str(uri).split("#")[-1]


def first_val(subj, pred, default="—"):
    for o in GRAPH.objects(subj, pred):
        return str(o.value) if isinstance(o, Literal) else label_of(o)
    return default


def sparql(q: str):
    try:
        res = GRAPH.query(PREFIXES + q)
        vars_list = [str(v) for v in res.vars] if res.vars else []
        rows = [
            [str(c.value) if isinstance(c, Literal) else str(c).split("#")[-1]
             for c in row]
            for row in res
        ]
        return vars_list, rows
    except Exception as e:
        print(f"[SPARQL ERROR] {e}\n{q}")
        return [], []


# ============================================================
# СПРАВОЧНИКИ
# ============================================================

def list_skills():
    return sorted(
        [{"uri": str(s), "local": str(s).split("#")[-1],
          "name": label_of(s),
          "level": first_val(s, NS.skillLevel, "—")}
         for s in GRAPH.subjects(RDF.type, NS.Skill)],
        key=lambda x: x["name"]
    )


def list_weapons():
    return sorted(
        [{"uri": str(w), "local": str(w).split("#")[-1],
          "name": label_of(w),
          "damage": int(first_val(w, NS.damage, 0)),
          "range": int(first_val(w, NS.range, 0))}
         for w in GRAPH.subjects(RDF.type, NS.Weapon)],
        key=lambda x: x["name"]
    )


def list_enemies():
    return sorted(
        [{"local": str(e).split("#")[-1],
          "name": label_of(e),
          "threat": int(first_val(e, NS.threatLevel, 0))}
         for e in GRAPH.subjects(RDF.type, NS.Enemy)],
        key=lambda x: -x["threat"]
    )


def list_items():
    return sorted(
        [{"local": str(i).split("#")[-1], "name": label_of(i)}
         for i in GRAPH.subjects(RDF.type, NS.Item)],
        key=lambda x: x["name"]
    )


def list_obstacles():
    return sorted(
        [{"local": str(o).split("#")[-1], "name": label_of(o)}
         for o in GRAPH.subjects(RDF.type, NS.Obstacle)],
        key=lambda x: x["name"]
    )


def list_robots():
    robots = []
    for r in GRAPH.subjects(RDF.type, NS.Robot):
        health = int(first_val(r, NS.health, 0))
        energy = int(first_val(r, NS.energy, 0))
        skills_uris = set(GRAPH.objects(r, NS.hasSkill))
        skills = [{"uri": str(s), "name": label_of(s),
                   "level": first_val(s, NS.skillLevel, "—")}
                  for s in skills_uris]
        weapons = [{"uri": str(w), "name": label_of(w),
                    "damage": int(first_val(w, NS.damage, 0)),
                    "range": int(first_val(w, NS.range, 0))}
                   for w in GRAPH.objects(r, NS.hasWeapon)]
        robots.append({
            "local": str(r).split("#")[-1],
            "label": label_of(r),
            "health": health,
            "energy": energy,
            "skills": skills,
            "weapons": weapons,
        })
    robots.sort(key=lambda x: x["label"])
    return robots


def find_robot_data(local):
    for r in list_robots():
        if r["local"] == local:
            return r
    return None


def robot_to_prefill(robot):
    return {
        "health": robot["health"],
        "energy": robot["energy"],
        "weapon_uri": robot["weapons"][0]["uri"] if robot["weapons"] else "",
        "skill_uris": [s["uri"] for s in robot["skills"]],
        "enemy": "",
        "item": "",
        "obstacle": "",
    }


def add_robot(name_ru, health, energy, weapon_uri, skill_uris):
    base_slug = slugify(name_ru)
    local_name = f"Robot_{base_slug}"
    robot_uri = NS[local_name]
    counter = 1
    while (robot_uri, RDF.type, NS.Robot) in GRAPH:
        counter += 1
        local_name = f"Robot_{base_slug}_{counter}"
        robot_uri = NS[local_name]

    GRAPH.add((robot_uri, RDF.type, NS.Robot))
    GRAPH.add((robot_uri, RDFS.label, Literal(name_ru, lang="ru")))
    GRAPH.add((robot_uri, NS.health, Literal(health, datatype=XSD.integer)))
    GRAPH.add((robot_uri, NS.energy, Literal(energy, datatype=XSD.integer)))
    if weapon_uri:
        GRAPH.add((robot_uri, NS.hasWeapon, URIRef(weapon_uri)))
    for s in skill_uris:
        GRAPH.add((robot_uri, NS.hasSkill, URIRef(s)))
    save_ontology()
    return local_name


# ============================================================
# КОНСУЛЬТАЦИЯ
# ============================================================

ITEM_OBS = {
    "Item_Medkit": "Obs_Item_Medkit",
    "Item_Crystal": "Obs_Item_Crystal",
    "Item_Shield": "Obs_Item_Shield",
    "Item_Key": "Obs_Item_Key",
    "Item_RepairKit": "Obs_Item_RepairKit",
    "Item_Ammo": "Obs_Item_Ammo",
}

OBSTACLE_OBS = {
    "Obstacle_Wall": "Obs_Obstacle_Wall",
    "Obstacle_Lava": "Obs_Obstacle_Lava",
    "Obstacle_Door": "Obs_Obstacle_Door",
    "Obstacle_Trap": "Obs_Obstacle_Trap",
}


def run_consultation(health, energy, enemy_local, item_local,
                     obstacle_local, weapon_uri, skill_uris):
    active_obs = set()
    reasons = {}

    def add_obs(obs_uri, reason):
        if obs_uri not in active_obs:
            active_obs.add(obs_uri)
            reasons[obs_uri] = reason

    # Здоровье
    if health < 20:
        add_obs(NS.Obs_CriticalHealth, f"Здоровье = {health} (ниже 20)")
    elif health < 40:
        add_obs(NS.Obs_LowHealth, f"Здоровье = {health} (20–40)")
    elif health < 60:
        add_obs(NS.Obs_MediumHealth, f"Здоровье = {health} (40–60)")
    else:
        add_obs(NS.Obs_GoodHealth, f"Здоровье = {health} (60+)")

    # Энергия
    if energy < 15:
        add_obs(NS.Obs_CriticalEnergy, f"Энергия = {energy} (ниже 15)")
    elif energy < 30:
        add_obs(NS.Obs_LowEnergy, f"Энергия = {energy} (15–30)")

    # Противник
    if enemy_local:
        enemy_uri = NS[enemy_local]
        add_obs(NS.Obs_Enemy, f"Видит: {label_of(enemy_uri)}")
        threat = int(first_val(enemy_uri, NS.threatLevel, 0))
        if threat <= 4:
            add_obs(NS.Obs_WeakEnemy, f"Угроза {threat} (≤ 4)")
        elif threat <= 7:
            add_obs(NS.Obs_MediumThreatEnemy, f"Угроза {threat} (5–7)")
        else:
            add_obs(NS.Obs_HighThreatEnemy, f"Угроза {threat} (≥ 8)")
        if "Turret" in enemy_local:
            add_obs(NS.Obs_Enemy_Turret, "Противник — турель")
        if "Sniper" in enemy_local:
            add_obs(NS.Obs_Enemy_Sniper, "Противник — снайпер")
        if "Heavy" in enemy_local:
            add_obs(NS.Obs_Enemy_Heavy, "Противник — тяжёлый робот")

    # Предмет
    if item_local:
        item_uri = NS[item_local]
        add_obs(NS.Obs_Item, f"Видит: {label_of(item_uri)}")
        obs_name = ITEM_OBS.get(item_local)
        if obs_name:
            add_obs(NS[obs_name], f"Рядом: {label_of(item_uri)}")

    # Препятствие
    if obstacle_local:
        obs_name = OBSTACLE_OBS.get(obstacle_local)
        if obs_name:
            add_obs(NS[obs_name], f"На пути: {label_of(NS[obstacle_local])}")
            add_obs(NS.Obs_Obstacle, f"На пути: {label_of(NS[obstacle_local])}")
        else:
            add_obs(NS.Obs_Obstacle, "На пути препятствие")

    # Оружие
    if weapon_uri:
        weapon = URIRef(weapon_uri)
        add_obs(NS.Obs_HasWeapon, f"Оружие: {label_of(weapon)}")
        w_range = int(first_val(weapon, NS.range, 0))
        w_damage = int(first_val(weapon, NS.damage, 0))
        if w_range >= 40:
            add_obs(NS.Obs_HasLongRangeWeapon, f"Дальность {w_range} (≥ 40)")
        if w_damage >= 60:
            add_obs(NS.Obs_HasHighDamageWeapon, f"Урон {w_damage} (≥ 60)")

    # Навыки  ← ИСПРАВЛЕНО: Skill_Hacking → Obs_HasSkill_Hacking
    for skill_uri in skill_uris:
        local = str(skill_uri).split("#")[-1]      # "Skill_Hacking"
        short = local.replace("Skill_", "", 1)     # "Hacking"
        obs_uri = NS[f"Obs_HasSkill_{short}"]      # "Obs_HasSkill_Hacking"
        if (obs_uri, RDF.type, NS.Observation) in GRAPH:
            add_obs(obs_uri, f"Есть навык «{label_of(URIRef(skill_uri))}»")
        else:
            print(f"[WARN] Нет наблюдения Obs_HasSkill_{short}")

    # Применение правил
    fired_rules = []
    for rule in GRAPH.subjects(RDF.type, NS.BehaviorRule):
        required = set(GRAPH.objects(rule, NS.requires))
        forbidden = set(GRAPH.objects(rule, NS.forbids))
        if required.issubset(active_obs) and forbidden.isdisjoint(active_obs):
            prio = int(first_val(rule, NS.priority, 0))
            desc = first_val(rule, NS.description, "")
            actions = [first_val(a, NS.actionTitle, label_of(a))
                       for a in GRAPH.objects(rule, NS.recommendsAction)]
            fired_rules.append({
                "rule": label_of(rule),
                "description": desc,
                "priority": prio,
                "actions": actions,
                "required_labels": [label_of(o) for o in required],
                "forbidden_labels": [label_of(o) for o in forbidden],
            })
    fired_rules.sort(key=lambda x: -x["priority"])

    top = None
    if fired_rules and fired_rules[0]["actions"]:
        top = {"action": fired_rules[0]["actions"][0],
               "rule": fired_rules[0]["rule"],
               "priority": fired_rules[0]["priority"]}

    observations = [(label_of(o), reasons[o]) for o in active_obs]
    observations.sort(key=lambda x: x[0])

    return {"observations": observations,
            "fired_rules": fired_rules,
            "top_recommendation": top}


# ============================================================
# SPARQL-запросы
# ============================================================

PREDEFINED_QUERIES = [
    ("Все роботы и их характеристики", """
        SELECT ?robot ?label ?health ?energy WHERE {
          ?robot rdf:type rg:Robot ; rg:health ?health ; rg:energy ?energy .
          OPTIONAL { ?robot rdfs:label ?label . }
        }
    """),
    ("Противники с высокой угрозой", """
        SELECT ?enemy ?label ?threat WHERE {
          ?enemy rdf:type rg:Enemy ; rg:threatLevel ?threat .
          OPTIONAL { ?enemy rdfs:label ?label . }
          FILTER(xsd:integer(?threat) >= 6)
        }
    """),
    ("Правила и рекомендуемые действия", """
        SELECT ?rule ?priority ?action WHERE {
          ?rule rdf:type rg:BehaviorRule ;
                rg:priority ?priority ;
                rg:recommendsAction ?act .
          ?act rg:actionTitle ?action .
        } ORDER BY DESC(?priority)
    """),
    ("Роботы с низким здоровьем", """
        SELECT ?robot ?health WHERE {
          ?robot rdf:type rg:Robot ; rg:health ?health .
          FILTER(xsd:integer(?health) < 40)
        }
    """),
    ("Оружие роботов", """
        SELECT ?robot ?weapon ?damage ?range WHERE {
          ?robot rdf:type rg:Robot ; rg:hasWeapon ?weapon .
          ?weapon rg:damage ?damage ; rg:range ?range .
        } ORDER BY DESC(xsd:integer(?damage))
    """),
    ("Содержимое уровней", """
        SELECT ?level ?entity WHERE {
          ?level rdf:type rg:GameEnvironment ; rg:contains ?entity .
        }
    """),
    ("Навыки роботов", """
        SELECT ?robot ?skill ?skillLevel WHERE {
          ?robot rdf:type rg:Robot ; rg:hasSkill ?skill .
          ?skill rg:skillLevel ?skillLevel .
        } ORDER BY DESC(xsd:integer(?skillLevel))
    """),
    ("Правила: требования и исключения", """
        SELECT ?rule ?required ?forbidden WHERE {
          ?rule rdf:type rg:BehaviorRule ; rg:requires ?required .
          OPTIONAL { ?rule rg:forbids ?forbidden . }
        }
    """),
]


# ============================================================
# МАРШРУТЫ
# ============================================================

@app.route("/", methods=["GET", "POST"])
def workplace():
    selected = None
    result = None
    message = None
    prefill = {
        "health": 100, "energy": 100,
        "weapon_uri": "", "skill_uris": [],
        "enemy": "", "item": "", "obstacle": "",
    }

    if request.method == "POST":
        action = request.form.get("action", "")

        if action == "select_robot":
            local = request.form.get("robot_local", "")
            selected = find_robot_data(local)
            if selected:
                prefill = robot_to_prefill(selected)

        elif action == "create_robot":
            name = request.form.get("name", "").strip()
            if not name:
                message = "Введите имя робота."
            else:
                health = int(request.form.get("health", 100) or 100)
                energy = int(request.form.get("energy", 100) or 100)
                weapon_uri = request.form.get("weapon", "") or None
                skill_uris = [request.form[k] for k in request.form
                              if k.startswith("skill_") and request.form[k]]
                local = add_robot(name, health, energy, weapon_uri, skill_uris)
                selected = find_robot_data(local)
                prefill = robot_to_prefill(selected)
                message = f"Робот «{name}» создан и загружен в анализ."

        elif action == "analyze":
            local = request.form.get("current_robot", "")
            selected = find_robot_data(local)

            health = int(request.form.get("health", 100) or 100)
            energy = int(request.form.get("energy", 100) or 100)
            enemy = request.form.get("enemy", "") or None
            item = request.form.get("item", "") or None
            obstacle = request.form.get("obstacle", "") or None
            weapon_uri = request.form.get("weapon", "") or None
            skill_uris = [request.form[k] for k in request.form
                          if k.startswith("skill_") and request.form[k]]

            prefill = {
                "health": health, "energy": energy,
                "weapon_uri": weapon_uri or "",
                "skill_uris": skill_uris,
                "enemy": enemy or "", "item": item or "",
                "obstacle": obstacle or "",
            }
            result = run_consultation(
                health, energy, enemy, item, obstacle, weapon_uri, skill_uris
            )

    return render_template(
        "workplace.html",
        selected=selected, result=result, message=message,
        prefill=prefill,
        robots=list_robots(),
        all_skills=list_skills(),
        all_weapons=list_weapons(),
        all_enemies=list_enemies(),
        all_items=list_items(),
        all_obstacles=list_obstacles(),
    )


@app.route("/sparql", methods=["GET", "POST"])
def sparql_page():
    selected_idx = 0
    custom_q = ""
    vars_list = []
    rows = None
    error = None
    if request.method == "POST":
        if "custom_query" in request.form:
            custom_q = request.form.get("custom_query", "").strip()
            q_text = custom_q if custom_q.upper().lstrip().startswith("PREFIX") \
                     else PREFIXES + custom_q
            try:
                res = GRAPH.query(q_text)
                vars_list = [str(v) for v in res.vars] if res.vars else []
                rows = [
                    [str(c.value) if isinstance(c, Literal) else str(c).split("#")[-1]
                     for c in row]
                    for row in res
                ]
            except Exception as e:
                error = f"Ошибка запроса: {e}"
        else:
            idx = int(request.form.get("query_idx", 0))
            selected_idx = idx
            vars_list, rows = sparql(PREDEFINED_QUERIES[idx][1])
    return render_template("sparql.html",
                           predefined=PREDEFINED_QUERIES,
                           selected_idx=selected_idx,
                           vars_list=vars_list, rows=rows,
                           custom_q=custom_q, error=error,
                           var_labels=VAR_LABELS)


if __name__ == "__main__":
    print("Триплетов:", len(GRAPH))
    print("Роботы:", [label_of(r) for r in GRAPH.subjects(RDF.type, NS.Robot)])
    app.run(debug=True, port=5000, use_reloader=False)