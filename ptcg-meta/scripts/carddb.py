"""Card database: pokemon-tcg-data repo (EN) + Limitless page cache.
Provides lookup by (set code, number), print-group legality now/post-rotation, and card text.
"""
import gzip, json, os, glob, re, unicodedata
def norm(s):
    """Card name without accents, case or punctuation, for comparing names from different sources."""
    return re.sub(r"[^a-z0-9]", "", unicodedata.normalize("NFKD", s or "").encode("ascii", "ignore").decode().lower())
BASIC_ENERGY = {"Grass Energy", "Fire Energy", "Water Energy", "Lightning Energy", "Psychic Energy",
                "Fighting Energy", "Darkness Energy", "Metal Energy", "Fairy Energy"}
LEGAL_NOW = {"H", "I", "J"}
LEGAL_POST = {"I", "J", "K"}

class CardDB:
    def __init__(self, datadir):
        cdir = os.path.join(datadir, "cards")
        sets = json.load(open(os.path.join(cdir, "sets_en.json")))
        self.code_of = {}
        for s in sets:
            code = s.get("ptcgoCode") or s["id"]
            code = {"PR-SV": "SVP"}.get(code, code)
            self.code_of[s["id"]] = code
        self.by_key = {}
        for f in glob.glob(os.path.join(cdir, "*.json")):
            sid = os.path.basename(f)[:-5]
            if sid not in self.code_of:
                continue
            for c in json.load(open(f)):
                key = (self.code_of[sid], c["number"])
                if key in self.by_key and sid.endswith("c"):
                    continue  # prefer main 30C set over classic collection on collisions
                c["_set"] = self.code_of[sid]
                self.by_key[key] = c
        self.en_codes = set(json.load(open(os.path.join(cdir, "en_codes.json"))))
        cp = os.path.join(cdir, "limitless_cache.json")
        self.lcache = json.load(open(cp)) if os.path.exists(cp) else json.load(gzip.open(cp + ".gz", "rt", encoding="utf-8")) if os.path.exists(cp + ".gz") else {}

    def lang_of(self, setc, num=None, name=None):
        """'en' or 'jp'. Some set codes (MEE, MA, SVP, XY...) exist in both languages, and Limitless writes a Japanese
        print that has no English twin under its Japanese code. So for a shared code the English card at that number
        must also have the card's name; if it doesn't, the card is the Japanese one."""
        if setc not in self.en_codes: return "jp"
        if name and num is not None:
            c = self.by_key.get((setc, str(num))) or self.lcache.get(f"en|{setc}|{num}") or {}
            if c.get("name") and norm(c["name"]) != norm(name): return "jp"
        return "en"

    def get(self, setc, num, name=None):
        return self.by_key.get((setc, str(num))) if self.lang_of(setc, num, name) == "en" else None

    def lim(self, setc, num, name=None):
        return self.lcache.get(f"{self.lang_of(setc, num, name)}|{setc}|{num}")

    def mark(self, setc, num, name=None):
        c = self.get(setc, num, name)
        if c and c.get("regulationMark"):
            return c["regulationMark"]
        l = self.lim(setc, num, name)
        return l.get("mark") if l else None

    def print_marks(self, setc, num, name):
        """Marks of all functional reprints (international), using the Limitless prints table."""
        marks = set()
        m = self.mark(setc, num, name)
        if m: marks.add(m)
        l = self.lim(setc, num, name)
        unknown = []
        if l:
            for p in l["prints"]["int"]:
                if p.get("current"):
                    continue
                pm = self.mark(p["set"], p["number"])
                if pm: marks.add(pm)
                else: unknown.append(f'{p["set"]} {p["number"]}')
        return marks, unknown

    def jp_print_sets(self, setc, num, name=None):
        l = self.lim(setc, num, name)
        return [p["set"] for p in l["prints"]["jp"] if not p.get("current")] if l else []

    def status(self, setc, num, name):
        """Returns dict: legal_now, legal_post (international), marks, unknown prints."""
        if name in BASIC_ENERGY:
            return {"legal_now": True, "legal_post": True, "marks": ["basic"], "unknown": []}
        marks, unknown = self.print_marks(setc, num, name)
        return {"legal_now": bool(marks & LEGAL_NOW) or not marks, "legal_post": bool(marks & LEGAL_POST),
                "marks": sorted(marks), "unknown": unknown}

    def basic_of(self, name):
        """The Basic at the bottom of a Pokémon's evolution line, by name ('' if unknown)."""
        if not hasattr(self, "_from"):
            self._from = {}
            for l in self.lcache.values():
                m = re.search(r"Evolves from (.+)$", (l or {}).get("type_line") or "")
                if m and l.get("name"): self._from[l["name"]] = m.group(1).strip()
            for c in self.by_key.values():
                if c.get("evolvesFrom"): self._from[c["name"]] = c["evolvesFrom"]
        for _ in range(3):
            if name not in self._from: return name
            name = self._from[name]
        return name

    def facts(self, setc, num, name=None):
        """HP, types, stage, Weakness, Resistance, retreat and Ability/attack names of one print, from the card JSON or,
        for cards it doesn't have (Japanese-only, promos), from the Limitless page."""
        c = self.get(setc, num, name)
        if c:
            return {"supertype": c.get("supertype", ""), "subtypes": c.get("subtypes") or [], "hp": c.get("hp") or "",
                    "types": c.get("types") or [], "retreat": c.get("convertedRetreatCost", 0 if c.get("hp") else ""), "evolves_from": c.get("evolvesFrom") or "",
                    "weak": [w["type"] for w in c.get("weaknesses") or []], "resist": [r["type"] for r in c.get("resistances") or []],
                    "effects": [a["name"] for a in (c.get("abilities") or []) + (c.get("attacks") or [])]}
        l = self.lim(setc, num, name) or {}
        tl = l.get("type_line") or ""; txt = " ".join(l.get("text") or [])
        if not tl: return {}
        parts = [x.strip() for x in tl.split(" - ")]
        out = {"supertype": parts[0], "subtypes": [{"Tool": "Pokémon Tool"}.get(x, x) for x in parts[1:] if not x.startswith("Evolves from")],
               "hp": "", "types": [], "retreat": "", "evolves_from": next((x[len("Evolves from "):] for x in parts if x.startswith("Evolves from ")), ""),
               "weak": [], "resist": [], "effects": [x.replace(";", ",") for x in (l.get("text") or [])[1:2]]}
        if parts[0].startswith("Pok"):
            nm = l.get("name") or ""
            out["subtypes"] += ["ex"] if nm.endswith(" ex") else []
            out["subtypes"] += ["MEGA"] if nm.startswith("Mega ") and nm.endswith(" ex") else []
            m = re.search(r" - (\w+) - (\d+) HP", txt)
            if m: out["types"], out["hp"] = [m.group(1)], m.group(2)
            for k, pat in (("weak", r"Weakness: (\w+)"), ("resist", r"Resistance: (\w+)")):
                m = re.search(pat, txt)
                if m and m.group(1).lower() != "none": out[k] = [m.group(1)]
            m = re.search(r"Retreat: (\d+)", txt)
            if m: out["retreat"] = int(m.group(1))
        return out

    def text(self, setc, num, name=None):
        c = self.get(setc, num, name)
        if c:
            parts = []
            for a in c.get("abilities", []) or []:
                parts.append(f'[{a.get("type")}] {a["name"]}: {a.get("text","")}')
            for a in c.get("attacks", []) or []:
                cost = "".join(x[0] if x != "Colorless" else "C" for x in a.get("cost", []))
                parts.append(f'[Attack {cost}] {a["name"]} {a.get("damage","")}: {a.get("text","")}')
            for r in c.get("rules", []) or []:
                parts.append(f"[Rule] {r}")
            hp = c.get("hp"); rc = c.get("convertedRetreatCost")
            head = f'{c["name"]} ({c["supertype"]}/{",".join(c.get("subtypes") or [])}) HP{hp} RC{rc} {",".join(c.get("types") or [])} mark {c.get("regulationMark")}'
            return head + "\n   " + "\n   ".join(parts)
        l = self.lim(setc, num, name)
        return (" | ".join(l["text"]) + f' mark {l.get("mark")}') if l else None
