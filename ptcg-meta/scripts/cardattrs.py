"""Card attribute helpers shared by the models."""
import os, re
import pandas as pd
import model_config as C

def load_attrs(D):
    """card_key -> facts of that card, from processed/cards.csv (written by build_dataset.py)."""
    cm = pd.read_csv(os.path.join(D, "processed", "cards.csv"), dtype=str, keep_default_na=False).set_index("card_key")
    out = {}
    for key, r in cm.iterrows():
        subs = [s.strip() for s in re.split(r"[,/]", r["subtypes"]) if s.strip()]
        is_pok = r["supertype"].startswith("Pok")
        stage = 0 if "Basic" in subs else 1 if "Stage 1" in subs else 2 if "Stage 2" in subs else (0 if is_pok else None)
        rule_box = is_pok and any(s in subs for s in ("ex", "MEGA", "V", "VSTAR", "VMAX", "Radiant"))
        effects = r["effects"].split(";") if r["effects"] else []
        needs = C.ENGINE_NEEDS.get(r["name"])
        out[key] = {"name": r["name"], "cat": r["cat"], "supertype": r["supertype"], "subtypes": subs, "is_pokemon": is_pok,
                    "stage": stage, "is_basic": is_pok and stage == 0, "rule_box": bool(rule_box),
                    "is_ex": is_pok and "ex" in subs, "is_mega": is_pok and "MEGA" in subs,
                    "hp": float(r["hp"]) if r["hp"] else None, "types": r["types"].split(",") if r["types"] else [],
                    "weak": r["weak"].split(",") if r["weak"] else [], "resist": r["resist"].split(",") if r["resist"] else [],
                    "retreat": float(r["retreat"]) if r["retreat"] else None,
                    "evolves_from": r["evolves_from"], "basic": r["basic"], "effects": effects,
                    # does this print have the Ability or attack its ENGINES entry describes? (same name, different card)
                    "engine_ok": r["name"] in C.ENGINES and (needs is None or any(n in e for n in needs for e in effects)),
                    "is_item": "Item" in subs, "is_supporter": "Supporter" in subs, "is_tool": "Pokémon Tool" in subs,
                    "is_stadium": "Stadium" in subs, "legal_post": int(r["legal_post"]), "marks": r["marks"]}
    return out

def top_prints(D, window="CUR"):
    """name -> card_key of the print of each Pokémon that most lists play: in the window, else in any window."""
    out = {}
    for f in (f"card_inventory_{window}.csv", "card_inventory_all_events.csv"):
        inv = pd.read_csv(os.path.join(D, "out", f), usecols=["card_key", "name", "cat", "lists"])
        inv = inv[inv["cat"] == "pokemon"].sort_values(["lists", "card_key"], ascending=[False, True]).drop_duplicates("name")
        for n, k in zip(inv["name"], inv["card_key"]): out.setdefault(n, k)
    return out
