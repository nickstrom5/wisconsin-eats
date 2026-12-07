"""Matching map listings to official license records (used by calibrate.py and wisconsin.py).

The words of an address (its street and town, and words of where a place is: MALL, SUITE, LEVEL ...) are no evidence of the same
business (Nick's "Yes, fix them", 3 Dec 2026): every tenant of 2625 N Downer Ave may carry "Downer" in its name, so "Via Downer"
was paired with BelAir Cantina Downer and showed its license, and "Pho Lovers" on Lovers Lane Rd carried a Dunkin' whose licensee
is "VN Lovers Lane". A pair has to pass the test on the whole names, as before, and then the same test on the names without the
words of the pair's own address ("VIA" / "BELAIR CANTINA"), or be the same name apart from them ("State Street Pizza Pub" on
State St, "McFarland Tavern" / "Byrne's McFarland Tavern").

At the same street address a pairing that test refuses still stands for a reason in same_place() (4 Dec 2026): the record is the
venue's host (Museum Café / MILWAUKEE ART MUSEUM), the names agree allowing a spelling slip, an acronym or a number word, or,
only where the record is its address's one business, the listing says it is at the record's place or the names have nothing
distinctive left and name the same kind of place. So the rule only ever removes a pairing the old test made.

A venue on its host's record is not the host (Nick's rule: a place shows its own record, never a neighbour's): official_match
returns each pairing's reason (Pairings.why: "name", or "host" when only a host reason admits it). A "host" pairing keeps the
listing and its license, but gives an inspection result only through host_result(): a host record that names the venue, or the
host's one inspected record when it names no other outlet.

The rule, its helpers and its word lists (from _CANON to record_names) are California's, byte for byte:
ca-eats/pipeline/listings_util.py, sha256 21c1843a51197b57d4cc873784746862a96051ad8c855eef5cbdc8e49cc6c264. Wisconsin's own are
address_crowd, official_match and pair_at_address (its street keys, no zip codes, its distance factor), and the words it brings
from common.py: GENERIC, and LEGAL_W passed as town_words. test_matching.py checks the copy against California's file.

Wisconsin's second pass has one reason more, for a Dane County row with no address point (pair_at_address, "licensee"): the
row names the licence holder, not the trade name, and it is the one business at the listing's address in the listing's town.
"""
import math, re, unicodedata
from rapidfuzz import fuzz
from rapidfuzz.distance import OSA
from common import name_sim, norm_name, _stems, GENERIC, canon_city, town_key
from official import street_key, street_nums

# one spelling for street types, so "SPRING STREET BAR" at 626 S Spring St loses STREET as the address's ST
_CANON = {"STREET": "ST", "AVENUE": "AVE", "AV": "AVE", "BOULEVARD": "BLVD", "ROAD": "RD", "DRIVE": "DR", "LANE": "LN", "COURT": "CT",
          "PLACE": "PL", "PARKWAY": "PKWY", "HIGHWAY": "HWY", "CIRCLE": "CIR", "TERRACE": "TER", "SQUARE": "SQ", "PLAZA": "PLZ",
          "TRAIL": "TRL", "SUITE": "STE"}


def _fold(w):
    w = _CANON.get(w, w)
    return w[:-1] if len(w) > 3 and w.endswith("S") and w not in GENERIC else w


def place_words(*parts):
    """The words of a street address and a town ("6801 W Hollywood Blvd", "Manhattan Beach"), folded like name words."""
    return {_fold(w) for p in parts if isinstance(p, str) for w in norm_name(p).split()}


def without_place(k, place):
    """A name key without the words of the address it stands at ("GROM HOLLYWOOD" at Hollywood Blvd -> "GROM")."""
    return " ".join(w for w in k.split() if _fold(w) not in place)


_LOOSE_DROP = {"THE", "AND", "OF", "INC", "LLC", "CO", "CORP", "CORPORATION", "LTD", "DBA"}


def loose_words(name):
    """A name's words with CAFE and RESTAURANT kept (norm_name drops them): "Cambridge Café" -> {CAMBRIDGE, CAFE}."""
    if not isinstance(name, str):
        return frozenset()
    n = "".join(c for c in unicodedata.normalize("NFKD", name) if not unicodedata.combining(c)).upper()
    n = n.replace("&", " AND ").replace("'S", "S").replace("’S", "S")
    return frozenset(_fold(w) for w in re.sub(r"[^A-Z0-9 ]", " ", n).split() if w not in _LOOSE_DROP and not re.fullmatch(r"\d{2,}", w))


def _contained(a, b, place):
    """One name's words all in the other's, sharing more than address words and more than generic words."""
    small, big = (a, b) if len(a) <= len(b) else (b, a)
    return bool(small) and small <= big and bool(small - place) and bool(small - GENERIC)


def same_name(k, rk, place, lw=None, rw=None):
    """The same business name, address words and all: the same written together ("SUSHI WEST" / "SUSHIWEST", "THE SIDEWALK
    CAFE" / "THE SIDE WALK CAFE"), or one name all in the other, sharing more than address words ("MCFARLAND TAVERN" /
    "BYRNE'S MCFARLAND TAVERN", "SAN CLEMENTE SUSHI" / "SAN CLEMENTE SUSHI COMPANY"; not "BELLEVUE" / "BELLEVUE GRILL" in
    Bellevue). lw, rw: the names' loose_words, when the raw names are at hand ("Cambridge Café" / "Restaurant
    Operations-Cambridge Cafe": CAFE is a word they share)."""
    if fuzz.ratio(k.replace(" ", ""), rk.replace(" ", "")) >= 92:
        return True
    if _contained({_fold(w) for w in k.split()}, {_fold(w) for w in rk.split()}, place):
        return True
    return bool(lw and rw) and _contained(lw, rw, place)


def _close_words(a, b):
    """A distinctive word in common, allowing a spelling slip ("HIMAL CHULI" / "HIMALI CHULO")."""
    return any(x == y or (len(x) >= 5 and len(y) >= 5 and fuzz.ratio(x, y) >= 85) for x in a for y in b)


def name_evidence(k, keys, place, town_words=frozenset(), lw=None, rw=None):
    """(similarity, a distinctive word in common) of a listing's name key and a record's name keys, the address words of
    the pair (`place`) left out of both. The same name (same_name) is full evidence. When either side is nothing but address
    words, only the same whole name counts ("THE GROVE CAFE" at The Grove; not "CAFE BELLEVUE" and BELLEVUE GRILL)."""
    if any(same_name(k, rk, place, lw, rw) for rk in keys):
        return 96, True
    kr = without_place(k, place)
    rkr = [x for x in (without_place(rk, place) for rk in keys) if x]
    if kr and rkr:
        s = max(name_sim(kr, x) for x in rkr)
        mine = _stems(kr) - GENERIC - town_words
        theirs = set().union(*[(_stems(x) - GENERIC - town_words) for x in rkr])
        return s, bool(mine & theirs) or _close_words(mine, theirs)
    return 60, False


# ---------------------------------------------------------------- the same place at the same street address (4 Dec 2026)
# words of where a place is, never of what it is: every tenant of a mall or an airport may carry them
LOCATION = {"MALL", "TERMINAL", "CONCOURSE", "FOODCOURT", "KIOSK", "LEVEL", "FLOOR", "UNIT", "SUITE", "STE", "BLDG", "BUILDING"}
# a record's second name that is a note on where it is ("DEL AMO 2ND LEVEL ACROSS DIN TAI FUNG"), not a name; a programme's name
# says what is there ("STARBUCKS INSIDE VONS", "TARGET STARBUCKS 2ND LEVEL") and stays
NOTE = re.compile(r"\b(ACROSS|ENTRANCE|LOCATED|BEHIND|NEXT TO|NEAR|BETWEEN|OPPOSITE)\b")
NUMBER_WORDS = {"ONE", "TWO", "THREE", "FOUR", "FIVE", "SIX", "SEVEN", "EIGHT", "NINE", "TEN", "ELEVEN", "TWELVE", "TWENTY",
                "THIRTY", "FORTY", "FIFTY", "SIXTY", "SEVENTY", "EIGHTY", "NINETY", "HUNDRED", "NUMBER"}
_FILLER = {"THE", "AND", "OF", "INC", "LLC", "CO", "CORP", "CORPORATION", "LTD", "DBA", "BY", "AT", "ON", "IN", "A", "AN", "FOR",
           "TO", "LP", "LLP", "INCORPORATED", "AKA", "MR", "MRS", "MS", "MISTER"} | NUMBER_WORDS
_STREET_TYPES = {"ST", "AVE", "BLVD", "RD", "DR", "LN", "CT", "PL", "PKWY", "HWY", "CIR", "TER", "SQ", "PLZ", "TRL", "STE", "WAY"}
# kinds of place: the generic words of one family name one kind (a cafe and a bakery are one kind; a bakery and a bistro are not)
KINDS = [
    {"BAR", "PUB", "TAVERN", "LOUNGE", "SALOON", "TAPHOUSE", "TAPROOM", "ALEHOUSE", "ALE", "SPORTS", "COCKTAIL", "BREWPUB", "CLUB",
     "NIGHTCLUB", "CANTINA", "WINEBAR", "BEER"},
    {"CAFE", "CAFFE", "COFFEE", "ESPRESSO", "COFFEEHOUSE", "ROASTER", "ROASTERY", "TEA", "CAFETERIA",
     "BAKERY", "BAKE", "BAKESHOP", "PASTRY", "PATISSERIE", "PANADERIA", "DONUT", "DONUTS", "BISCUIT"},
    {"GRILL", "GRILLE", "BISTRO", "DINER", "DINNER", "BRASSERIE", "TRATTORIA", "RISTORANTE", "OSTERIA", "BUFFET"},
    {"BREW", "BREWING", "BREWERY", "BREWHOUSE", "BEER", "TAPROOM", "ALE"},
    {"PIZZA", "PIZZERIA"},
    {"MARKET", "GROCERY", "STORE", "SHOP", "SHOPPE", "MART", "MINIMART", "DELI", "DELICATESSEN", "LIQUOR", "GENERAL"},
    {"WINE", "WINERY", "CELLARS", "VINEYARD", "VINEYARDS", "TASTING", "WINEBAR"},
    {"STEAK", "STEAKHOUSE"},
    {"TACO", "TACOS", "TAQUERIA", "MEXICAN", "BURRITO", "BURRITOS", "TORTAS", "BIRRIA", "MARISCOS", "CANTINA"},
    {"ICE", "CREAM", "CREAMERY", "FROZEN", "CUSTARD", "GELATO", "YOGURT"},
    {"BURGER", "BURGERS", "HAMBURGER"},
    {"SUSHI", "JAPANESE", "RAMEN"},
    {"PHO", "NOODLE", "NOODLES"},
]
# generic words that name no particular kind of place, so never contradict another name
VAGUE = {"NEW", "OLD", "BEST", "LITTLE", "BIG", "KING", "STAR", "ORIGINAL", "FAMOUS", "FRESH", "HOT", "GRAND", "GOLDEN", "FAMILY",
         "CORNER", "SPOT", "STOP", "PLACE", "COMPANY", "STATION", "VILLAGE", "TOWN", "CENTER", "PLAZA", "EXPRESS", "HOUSE", "ROOM",
         "HALL", "PATIO", "UNION", "NORTH", "SOUTH", "EAST", "WEST", "PARK", "SQUARE", "LAKE", "LAKES", "RIVER", "BAY", "BEACH",
         "VALLEY", "OCEAN", "SUNSET", "COAST", "COASTAL", "PACIFIC", "HARBOR", "ISLAND", "LA", "EL", "LOS", "LAS", "DE", "DEL", "Y",
         "CALIFORNIA", "CALI", "CA", "SF", "SD", "OC", "SOCAL", "NORCAL", "STATE", "DRIVE", "THRU", "INN", "LODGE", "RESORT", "SNACK",
         "SNACKS", "FUSION", "HUT", "WOK", "STREET", "AVENUE", "RESTAURANT", "RESTR", "FOOD", "FOODS", "KITCHEN", "CUISINE",
         "DINING", "EATERY", "EATS", "MEAL", "CATERING", "BEVERAGE", "BEVERAGES", "TRUCK", "BOWL", "LICENSE", "OPERATING"} | _STREET_TYPES
_GEN2 = GENERIC | VAGUE | {w for f in KINDS for w in f}
# words that say a place serves food or drink
_FOODISH = {w for f in KINDS for w in f} | (GENERIC - VAGUE) | {"RESTAURANT", "RESTR", "FOOD", "FOODS", "KITCHEN", "CUISINE",
                                                              "DINING", "EATERY", "EATS", "MEAL", "CATERING", "SNACK", "SNACKS"}
# a host's record takes the venues at its address: hotels, resorts, casinos, clubs' golf courses, museums, stadiums, campuses,
# hospitals at any address (a hotel brand even when it is the street's name); clubs, bowling alleys, billiard halls and cinemas
# only where no other business shares the address
HOST = {"HOTEL", "HOTELS", "RESORT", "RESORTS", "CASINO", "INN", "LODGE", "GOLF", "YACHT", "MUSEUM", "STADIUM", "ARENA", "BALLPARK",
        "ZOO", "UNIVERSITY", "COLLEGE", "CAMPUS", "HOSPITAL", "SPA"}
HOST_BRANDS = {"HILTON", "MARRIOTT", "MARRIOTTS", "HYATT", "SHERATON", "WESTIN", "PENDRY", "MONTAGE", "RITZ", "KIMPTON", "OMNI",
               "FAIRMONT", "DOUBLETREE", "WALDORF", "INTERCONTINENTAL", "LOEW", "LOEWS", "VICEROY", "MAYBOURNE", "DISNEYLAND"}
HOST_ALONE = {"CLUB", "CLUBHOUSE", "BOWL", "BOWLING", "LANE", "BILLIARD", "THEATRE", "THEATER"}
# same_place's reasons that pair a venue with its host, not with the venue itself (Pairings.why "host")
HOST_REASONS = {"a venue at its host's address", "the listing says it is at the record's place"}


class Pairings(dict):
    """official_match's result: {listing index: record index}, and why = {listing index: "name" or "host"}. "host": only a host
    reason admits the pairing (same_place: a venue at its host's address, or the listing says it is at the record's place), so
    the record is the venue's host's: it may keep the listing and give a licence's facts, but an inspection result only through
    host_result()."""

    def __init__(self):
        super().__init__()
        self.why = {}


def name_words(name):
    """A name's words in order: accents off, B.B.Q. and J & E joined (BBQ, JE), numbers and filler words out, folded like
    address words."""
    if not isinstance(name, str):
        return []
    n = "".join(c for c in unicodedata.normalize("NFKD", name) if not unicodedata.combining(c)).upper()
    n = n.replace("&", " AND ").replace("'S", "S").replace("’S", "S")
    out, run = [], []
    n = re.sub(r"\b([A-Z])\s+AND\s+(?=[A-Z]\b)", r"\1 ", re.sub(r"[^A-Z0-9 ]", " ", n))   # J & E -> JE, like B.B.Q. -> BBQ
    for t in n.split() + [""]:
        if len(t) == 1 and t.isalpha():
            run.append(t)
            continue
        if len(run) > 1:
            out.append("".join(run))
        run = []
        if t:
            out.append(t)
    return [_fold(t) for t in out if t not in _FILLER and not re.fullmatch(r"\d+(?:ST|ND|RD|TH|S)?", t)]


def _initials(name):
    """The first letters of a name's words, filler words and single letters included (CHICK-FIL-A -> CFA)."""
    if not isinstance(name, str):
        return ""
    n = "".join(c for c in unicodedata.normalize("NFKD", name) if not unicodedata.combining(c)).upper()
    return "".join(t[0] for t in re.sub(r"[^A-Z0-9 ]", " ", n.replace("&", " ")).split() if t[0].isalpha())


def _distinct(ws):
    return [w for w in ws if w not in _GEN2 and len(w) > 1]


def _agree(x, y):
    """The same word allowing a spelling slip (DOUNTS / DONUTS, REOSRT / RESORT)."""
    return x == y or (min(len(x), len(y)) >= 5 and (fuzz.ratio(x, y) >= 82 or OSA.distance(x, y) <= 1))


def _joined(ws):
    return set(ws) | {a + b for a, b in zip(ws, ws[1:])}


def _agree_any(a, b):
    return any(_agree(x, y) for x in _joined(a) for y in _joined(b))


def _acronym(lname, rname):
    """One name's first word is the other's initials (CFA / CHICK-FIL-A, AV / ANTELOPE VALLEY COUNTRY CLUB)."""
    for a, b in ((lname, rname), (rname, lname)):
        w = name_words(a)[:1]
        if w and 2 <= len(w[0]) <= 5 and w[0].isalpha() and w[0] not in _GEN2 and _initials(b).startswith(w[0]) and w != name_words(b)[:1]:
            return True
    return False


def _kinds(ws):
    return {i for w in ws for i, f in enumerate(KINDS) if w in f}


def _host(rw, R, alone):
    """A host's record: a host word among the words left after the address's (or in a name that is all address words), or a hotel
    brand anywhere in it; a club, bowling alley or billiard hall only where it is the address's one business."""
    words = set(R if R else rw)
    if words & HOST or "COUNTRY CLUB" in " ".join(R if R else rw) or set(rw) & HOST_BRANDS:
        return True
    return alone and bool(words & HOST_ALONE)


def _where(lname):
    """What a listing says it is at: "The Restaurant At Meadowood" -> [MEADOWOOD]."""
    parts = re.split(r"\s+(?:at|@)\s+|\s*@\s*", lname or "", maxsplit=1, flags=re.I)
    return name_words(parts[1]) if len(parts) == 2 else []


def same_place(lname, rnames, place, town, crowd):
    """Why a listing and a record at the same street address are one place although their names, the address's words out, have
    nothing distinctive in common; None when they are not. rnames: the record's names (its name, licensee, programme); place: the
    words of both addresses; town: the towns' words; crowd: the businesses at the record's address in its source (address_crowd)."""
    lw = name_words(lname)
    L = [w for w in lw if w not in place]
    DL = _distinct(L)
    at = [w for w in _where(lname) if w not in _GEN2]
    alone = crowd <= 1
    for rn in rnames:
        rw = name_words(rn)
        if not rw:
            continue
        R = [w for w in rw if w not in place]
        DR = _distinct(R)
        if (DL and DR and _agree_any(DL, DR)) or _acronym(lname, rn):
            return "the same name, allowing a spelling slip or an acronym"
        if _host(rw, R, alone):
            return "a venue at its host's address"
        if not alone:
            continue
        if at and set(at) <= set(rw) and set(at) - town and not _kinds([w for w in rw if w not in at]):
            return "the listing says it is at the record's place"
        if _kinds(L) and _kinds(R) and not _kinds(L) & _kinds(R):
            continue   # the generic words name different kinds of place (BAKERY / BISTRO)
        if not DL and not DR and (L or not R):
            return "nothing distinctive left on either side, the same kind of place"
        if (not DL or not DR) and lw and _agree(lw[0], rw[0]) and set(L) & _FOODISH:
            return "the same first word, nothing distinctive left on one side"
    return None


def bare_names_differ(lname, rnames, place):
    """The listing keeps no distinctive word once the address's are out, and no name of the record is the same words or shares
    one of its other words without naming another kind of place: at another street address such a pairing rests on the
    address's words alone ("Cafe Fillmore" at 1552 Fillmore St / THE FILLMORE at 1805 Geary Blvd; not Hollywood Burger /
    HOLLYWOOD BURGER at the next number, nor Stevenson Donuts & Bakery / STEVENSON DONUT AND BAKERY across the street)."""
    lw = name_words(lname)
    L = [w for w in lw if w not in place]
    if _distinct(L):
        return False
    for rn in rnames:
        rw = name_words(rn)
        R = [w for w in rw if w not in place]
        if set(rw) == set(lw) or (_agree_any(L, R) and not (_kinds(L) and _kinds(R) and not _kinds(L) & _kinds(R))):
            return False
    return True


def host_result(lname, town, records):
    """Which of a host's records may give a venue paired with it by a host reason only (Pairings.why "host") an inspection
    result: a list of record ids, empty for none. records: {id: (name, host_name, inspected)} for the host's records at the
    address in their source: the record's own name (its programme's, where the source names one), the host's name on it, and
    whether it was inspected. town: the towns' words.
    A record that names the venue is the venue's own: all the venue's words, or its distinctive words once the town's are out,
    are in it (spelling slips allowed): Marina Grill & Bar / HILTON GARDEN INN - MARINA BAR & GRILL, The Blvd / B. W. HOTEL LLC
    THE BLVD. A name of generic and town words only must pick out one record that way (The Bar takes neither a hotel's LOBBY
    BAR nor its POOL BAR). Otherwise only the host's one inspected record, and only when it names no other outlet (no word
    beyond the host's name and the venue's): Tgif / MARKET - SHERATON CERRITOS shows none. Several inspected records and none
    the venue's: none (Gemma at the Waldorf Astoria, not its EMPLOYEE BISTRO)."""
    W = name_words(lname)
    W2 = [w for w in W if w not in town]

    def names_venue(rn):
        RW = name_words(rn)
        has = lambda ws: bool(ws) and all(any(_agree(w, x) for x in RW) for w in ws)   # noqa: E731
        return has(W) or (bool(_distinct(W2)) and has(W2))

    own = [k for k, (rn, hn, inspected) in records.items() if inspected and names_venue(rn)]
    if own:
        return own if (_distinct(W2) or len(own) == 1) else []
    inspected = [k for k, (rn, hn, i_) in records.items() if i_]
    if len(inspected) == 1:
        rn, hn, _ = records[inspected[0]]
        extra = set(name_words(rn)) - set(name_words(hn)) - set(W) - set(town)
        return [] if extra else inspected
    return []


def record_names(name, keys):
    """A record's names for comparing: its name and its other keys, less notes on where it is."""
    ks = [x for x in keys if not NOTE.search(x)] or list(keys)
    return ks, [n for n in [name] + ks if isinstance(n, str) and n]


def address_crowd(R):
    """How many businesses (distinct names) share each record's street address in its source, the record's own included.
    California's function on Wisconsin's fields: R.street is already the street's key (official.street_key), and the records
    carry a town where California's carry a zip; the town is matched where both records have one."""
    names = [norm_name(n) if isinstance(n, str) else None for n in (R["name"] if "name" in R else [None] * len(R))]
    towns = [(town_key(canon_city(c) or "") or None) if isinstance(c, str) else None for c in (R["city"] if "city" in R else [None] * len(R))]
    keys = []
    for a, st, t in zip(R.addr, R.street, towns):
        nums = street_nums(a or "")
        keys.append((min(nums), st, t) if nums and isinstance(st, str) and st else None)
    at, at_street = {}, {}
    for j, k in enumerate(keys):
        if k:
            at.setdefault(k, set()).add(names[j])
            at_street.setdefault(k[:2], set()).add(names[j])
    out = []
    for k in keys:
        if not k:
            out.append(1)
            continue
        s = set(at[k]) | (at_street[k[:2]] if k[2] is None else at.get(k[:2] + (None,), set()))
        out.append(len(s - {None}))
    return out


def official_match(L, R, one_to_one=False, town_words=frozenset(), street_col="street"):
    """L: listings with name, k (name key), street, city, lat, lon. R: official records with keys, num, street, addr, city,
    lat, lon (and name). Returns Pairings, {listing index: official index} with each pairing's reason in .why ("name" or
    "host"). A match needs the same business name nearby, or the same street address with a distinctive (non-generic, non-town)
    name word in common; and the same again once the words of the pair's own address are left out of both names
    (name_evidence), or a reason why the two are one place at that address (same_place)."""
    if "name" not in L:   # a listing with no name at hand would lose every pairing away from the record's own street address
        raise ValueError("official_match needs the listings' own names (L.name) beside their name keys")
    by_addr, grid = {}, {}
    for j, (a, st) in enumerate(zip(R.addr, R.street)):
        for n in street_nums(a):
            if st:
                by_addr.setdefault((n, st), []).append(j)
    for j, (la, lo) in enumerate(zip(R.lat, R.lon)):
        if la == la and lo == lo:
            grid.setdefault((round(la / 0.0015), round(lo / 0.002)), []).append(j)
    rstems = [set().union(*[(_stems(k) - GENERIC - town_words) for k in ks]) if ks else set() for ks in R["keys"]]
    rnums = [street_nums(a) for a in R.addr]
    rcity = list(R["city"]) if "city" in R else [None] * len(R)
    rplace = [place_words(a, c) for a, c in zip(R.addr, rcity)]
    rtown = [place_words(c) for c in rcity]
    rloose = [loose_words(n) for n in R["name"]] if "name" in R else [None] * len(R)
    rnamed = [record_names(n, ks) for n, ks in zip(R["name"] if "name" in R else [None] * len(R), R["keys"])]
    crowd = address_crowd(R)
    lraw = list(L["name"])
    lcity = list(L["city"]) if "city" in L else [None] * len(L)
    pairs = []
    for i, (k, street, la, lo) in enumerate(zip(L.k, L[street_col], L.lat, L.lon)):
        if not k:
            continue
        _, st = street_key(street)
        nums = street_nums(street)
        cand = set()
        for n in nums:
            cand.update(by_addr.get((n, st), []))
        if la == la:
            gy, gx = round(la / 0.0015), round(lo / 0.002)
            for dy in (-1, 0, 1):
                for dx in (-1, 0, 1):
                    cand.update(grid.get((gy + dy, gx + dx), []))
        mine = _stems(k) - GENERIC - town_words
        lplace = place_words(street, lcity[i])
        ltown = place_words(lcity[i])
        lw = loose_words(lraw[i])
        for j in cand:
            same_addr = bool(st and R.street.iat[j] == st and nums & rnums[j])
            rl, ro = R.lat.iat[j], R.lon.iat[j]
            dist = math.hypot((rl - la) * 111000, (ro - lo) * 79000) if (rl == rl and la == la) else (40 if same_addr else 9999)
            s = max((name_sim(k, rk) for rk in R["keys"].iat[j]), default=0)
            shared = bool(mine & rstems[j]) or _close_words(mine, rstems[j])
            if not ((same_addr and (s >= 75 or shared)) or (dist <= 150 and s >= 88) or (dist <= 60 and s >= 80 and shared)):
                continue
            # and the same business without the words of the address (or the same name): else only the address agrees
            place = lplace | rplace[j] | LOCATION
            keys2, names2 = rnamed[j]
            s2, shared2 = name_evidence(k, keys2, place, town_words, lw, rloose[j])
            ok = (same_addr and (s2 >= 75 or shared2)) or (dist <= 150 and s2 >= 88) or (dist <= 60 and s2 >= 80 and shared2)
            if ok and not same_addr and bare_names_differ(lraw[i], names2, place):
                ok = False   # nothing but address and generic words, and not the same: only the same street address pairs them
            why = "name"
            if not ok and same_addr:
                reason = same_place(lraw[i], names2, place, ltown | rtown[j], crowd[j])
                ok, why = reason is not None, ("host" if reason in HOST_REASONS else "name")
            if ok:
                pairs.append((s + (15 if same_addr else 0) - dist / 20, i, j, why))
    out, taken_l, taken_r = Pairings(), set(), set()
    for sc, i, j, why in sorted(pairs, key=lambda t: -t[0]):
        if i in taken_l or (one_to_one and j in taken_r):
            continue
        taken_l.add(i); taken_r.add(j); out[i] = j; out.why[i] = why
    return out


def pair_at_address(k, name, street, city, rkeys, rname, rstreet, rcity, crowd, town_words=frozenset()):
    """wisconsin.py's second pass, for a license row with no location that only its street address brings to a listing (inside
    the row's own area): the rule as official_match applies it to a pair at one street address. The names agree without the
    words of the two addresses (similarity 75 or a distinctive word in common, on the record's keys rkeys: its own and the
    row's cleaned name), or there is a reason why the two are one place (same_place). Returns "name", "host", "licensee" or
    None. The address alone is no evidence: "Pub333" at 333 Main St, Green Bay, is not Capitol Lakes at 333 W Main St,
    Madison, nor is Poke-Mi its food hall's other stalls. (This branch's old test was the address alone, so there is no test
    on the whole names to pass first, as the first pass has.)

    "licensee" (4 Dec 2026): Dane County's rows often carry the licence holder and not the trade name ("Holmes, Marissa M" for
    Marie's Soul Food, "Roaring Fork Llc" for a Qdoba, "Hillel Foundation" for its restaurant). Unpaired, the place shows
    twice: the listing with no result, and the record under the holder's name with it. Such a row still pairs when the
    listing and the record are in the same town, the record is its address's one business, and its name carries no word of
    food or of a kind of place (_FOODISH), so it reads as an owner's or a company's name and not as another eatery's (not
    Mizuno Japanese Cuisine, not Bloom Bake Shop, not Monona Catering). The caller gives a row to a listing on this reason
    only when no listing at the address pairs by name or as a venue, and one listing alone could be meant."""
    place = place_words(street, city) | place_words(rstreet, rcity) | LOCATION
    keys2, names2 = record_names(rname, rkeys)
    s2, shared2 = name_evidence(k, keys2, place, town_words, loose_words(name), loose_words(rname))
    if s2 >= 75 or shared2:
        return "name"
    reason = same_place(name, names2, place, place_words(city) | place_words(rcity), crowd)
    if reason is not None:
        return "host" if reason in HOST_REASONS else "name"
    town, rtown = (town_key(canon_city(c) or "") for c in (city, rcity))
    rwords = name_words(rname)
    if town and town == rtown and crowd <= 1 and rwords and not set(rwords) & _FOODISH:
        return "licensee"
    return None
