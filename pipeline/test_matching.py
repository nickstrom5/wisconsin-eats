"""Tests for listings_util: the words of an address are no evidence of the same business (3 Dec 2026), and what still makes a
listing and a record at one street address the same place (4 Dec 2026).
Run: ../.venv/bin/python test_matching.py   (exits 1 on any failure)

"Via Downer" at 2625 N Downer Ave was paired with BelAir Cantina Downer and showed its license; "Pho Lovers" on Lovers Lane Rd
carried a Dunkin' (licensee "VN Lovers Lane"). A business named after its street or town must still find its own record
(State Street Pizza Pub, Milwaukee Brat House, Main Street Kitchen), a venue stays on its host's record (Museum Café on
MILWAUKEE ART MUSEUM) without taking another outlet's inspection result, and a license row that only its street address
brings to a listing has to pass the same test (Pub333 in Green Bay is not Capitol Lakes in Madison).

Every pair below is a real one from Milwaukee's and Dane County's lists, but for the ones marked made up; the coordinates are
stand-ins. The rule's helpers and word lists are California's, byte for byte: the last check holds the copy to that.
"""
import hashlib, os, sys

import pandas as pd

from common import norm_name, LEGAL_W
from official import street_key, _names
import listings_util as U

fails, n = [], 0
NAN = float("nan")


def check(label, got, want):
    global n
    n += 1
    if got != want:
        fails.append(f"{label}: got {got!r}, want {want!r}")


def rec(name, addr, city, lat=None, lon=None, keys=None):
    """an official record the way official.load() shapes it: name keys, the address, its street key"""
    return {"keys": [norm_name(k) for k in (keys or [name])], "name": name, "addr": addr, "num": street_key(addr)[0], "street": street_key(addr)[1],
            "city": city, "lat": NAN if lat is None else lat, "lon": NAN if lon is None else lon}


def pair(name, street, city, lat, lon, records, **kw):
    """(the record name the listing pairs with, the pairing's reason), or None"""
    L = pd.DataFrame([{"name": name, "k": norm_name(name), "street": street, "city": city, "lat": NAN if lat is None else lat, "lon": NAN if lon is None else lon}])
    R = pd.DataFrame(records)
    m = U.official_match(L, R, **kw)
    return (R.name.iat[m[0]], m.why[0]) if 0 in m else None


def match(name, street, city, lat, lon, records, **kw):
    """the record name the listing pairs with, or None"""
    p = pair(name, street, city, lat, lon, records, **kw)
    return p[0] if p else None


MKE = (43.0389, -87.9065)

# ---------------------------------------------------------------- a word of the street or the town is no evidence
check("Via Downer is not BelAir Cantina Downer (2625 N Downer Ave: the street's name)",
      match("Via Downer", "2625 N Downer Ave", "Milwaukee", 43.0655, -87.8778,
            [rec("BelAir Cantina Downer", "2625 N DOWNER AV", "Milwaukee", 43.0655, -87.8779)]), None)
check("Pho Lovers is not Dunkin Donuts, licensee VN LOVERS LANE (5430 N Lovers Lane Rd)",
      match("Pho Lovers", "5430 N Lovers Lane Rd", "Milwaukee", 43.1150, -88.0550,
            [rec("Dunkin Donuts", "5430 N LOVERS LANE RD B", "Milwaukee", 43.1150, -88.0551, keys=["Dunkin Donuts", "VN LOVERS LANE"])]), None)
kitchen = [rec("Wingstop", "733 N MILWAUKEE ST K117", "Milwaukee", MKE[0], MKE[1] - 0.0001, keys=["Wingstop", "GK MILWAUKEE WINGS"]),
           rec("Ziggy Mealz", "733 N MILWAUKEE ST K115", "Milwaukee", MKE[0], MKE[1] - 0.0001),
           rec("Bowls of Rice", "733-737 N Milwaukee ST K116", "Milwaukee", MKE[0], MKE[1] - 0.0001, keys=["BOWLS RICE", "HAPPY HOLDINGS BRAND WISCONSIN"]),
           rec("Midnight Cafe", "733 N MILWAUKEE ST K110", "Milwaukee", MKE[0], MKE[1] - 0.0001, keys=["MIDNIGHT"])]
check("Milk Can Hamburgers Milwaukee To-Go is not Wingstop, licensee GK MILWAUKEE WINGS, nor another of 733 N Milwaukee St's four kitchens",
      match("Milk Can Hamburgers Milwaukee To-Go", "733 N Milwaukee St", "Milwaukee", *MKE, kitchen), None)
check("Silver Spring Tavern is not the BP station up the street, licensee SILVER SPRING BP (3530 and 3606 W Silver Spring Dr)",
      match("Silver Spring Tavern", "3530 W Silver Spring Dr", "Milwaukee", 43.1190, -87.9570,
            [rec("BP Gas Station", "3606 W SILVER SPRING DR", "Milwaukee", 43.1190, -87.9581, keys=["BP Gas Station", "SILVER SPRING BP"])]), None)
check("a legal-name stub named for its town and its food is not the Culver's there (Sun Prairie Burgers, 1501 W Main St)",
      match("Sun Prairie Burgers", "1501 W Main St", "Sun Prairie", 43.1790, -89.2400, [rec("Culver's Of Sun Prairie", "1501 W MAIN ST", "Sun Prairie")]),
      None)
# a name that shares only the highway: refused by the rule (on the hand list, not pinned)
burke = [rec("Deforest Travel Center", "6162 US HIGHWAY 51", "Burke"), rec("Highway Cafe", "6162 US HIGHWAY 51", "Town Of Burke", keys=["HIGHWAY"])]
check("Highway Dhaba Bar & Grill is not paired with Highway Cafe on HIGHWAY alone, nor with Deforest Travel Center (6162 US Highway 51)",
      match("Highway Dhaba Bar & Grill", "6162 US-51", "DeForest", 43.2200, -89.3300, burke), None)

# ---------------------------------------------------------------- a business named after its street or town keeps its record
check("State Street Pizza Pub is State Street Pizza Pub (322 W State St)",
      pair("State Street Pizza Pub", "322 W State St", "Milwaukee", 43.0430, -87.9150,
           [rec("State Street Pizza Pub", "322 W STATE ST", "Milwaukee", 43.0430, -87.9151, keys=["State Street Pizza Pub", "PTM VENTURES"])]),
      ("State Street Pizza Pub", "name"))
check("Milwaukee Brat House is MILWAUKEE BRAT HOUSE (the street was renamed: Old World 3rd St / Martin L King Jr Dr)",
      match("Milwaukee Brat House", "1013 N Old World 3rd St", "Milwaukee", 43.0440, -87.9145,
            [rec("MILWAUKEE BRAT HOUSE", "1013 N Martin L King Jr DR", "Milwaukee", 43.0440, -87.9146)]), "MILWAUKEE BRAT HOUSE")
check("Milwaukee Steakhouse is Milwaukee Steakhouse (Bluemound Rd / BLUE MOUND RD)",
      match("Milwaukee Steakhouse", "6024 W Bluemound Rd", "Milwaukee", 43.0360, -87.9880,
            [rec("Milwaukee Steakhouse", "6024 W BLUE MOUND RD", "Milwaukee", 43.0360, -87.9881)]), "Milwaukee Steakhouse")
check("Harbor House is HARBOR HOUSE (550 N Harbor Dr)",
      match("Harbor House", "550 N Harbor Dr", "Milwaukee", 43.0380, -87.8950,
            [rec("HARBOR HOUSE", "550 N HARBOR DR", "Milwaukee", 43.0380, -87.8951, keys=["HARBOR HOUSE", "SRW ACQUISITION"])]), "HARBOR HOUSE")
check("one name wholly inside the other: McFarland Tavern is Byrne's Mcfarland Tavern (5915 Exchange St, McFarland)",
      match("McFarland Tavern", "5915 Exchange St", "McFarland", 43.0120, -89.2900, [rec("Byrne's Mcfarland Tavern", "5915 EXCHANGE ST", "Mcfarland")]),
      "Byrne's Mcfarland Tavern")
check("Lincoln Panaderia Bakery is Lincoln Bakery Inc (1023 W Lincoln Ave)",
      match("Lincoln Panaderia Bakery", "1023 W Lincoln Ave", "Milwaukee", 43.0030, -87.9250,
            [rec("Lincoln Bakery Inc", "1023 W LINCOLN AV", "Milwaukee", 43.0030, -87.9251, keys=["LINCOLN BAKERY"])]), "Lincoln Bakery Inc")
check("CAFE counts when the raw names are at hand: Cambridge Café is Restaurant Operations-Cambridge Cafe (2323 N Cambridge Ave)",
      match("Cambridge Café", "2323 N Cambridge Ave", "Milwaukee", 43.0600, -87.8900,
            [rec("Restaurant Operations-Cambridge Cafe", "2323 N CAMBRIDGE AV", "Milwaukee", 43.0600, -87.8901,
                 keys=["OPERATIONS CAMBRIDGE", "UNIVERSITY WISCONSIN MILWAUKEE"])]), "Restaurant Operations-Cambridge Cafe")
check("a legal name's initials: Pr Verona is Pizza Ranch - Verona (100 Keenan Ct, no coordinates on the record)",
      pair("Pr Verona", "100 Keenan Ct", "Verona", 42.9890, -89.5330, [rec("Pizza Ranch - Verona", "100 KEENAN CT", "Verona")]),
      ("Pizza Ranch - Verona", "name"))
# Dane County's records carry no coordinates: the street address finds them
dane_main = [rec("Main Street Kitchen", "120 E MAIN ST", "Stoughton"), rec("Hana Japanese Restaurant", "120 E MAIN ST", "Sun Prairie"),
             rec("The Viking", "120 E MAIN ST", "Mount Horeb")]
check("Main Street Kitchen is Main Street Kitchen, with no coordinates on the record (120 E Main St, Stoughton)",
      match("Main Street Kitchen", "120 E Main St", "Stoughton", 42.9170, -89.2170, dane_main), "Main Street Kitchen")
check("each listing at 120 E Main St finds its own record: Hana in Sun Prairie",
      match("Hana", "120 E Main St", "Sun Prairie", 43.1830, -89.2130, dane_main), "Hana Japanese Restaurant")
check("a name with no address word is matched as before (Mooyah, 695 S Grand Ave, Sun Prairie)",
      match("Mooyah", "695 S Grand Ave", "Sun Prairie", 43.1690, -89.2656, [rec("Mooyah", "695 S GRAND AVE", "Sun Prairie")]), "Mooyah")
check("no name at all in common and the same address is no pairing (Poke-Mi and Byang Vang at 2161 Zeier Rd)",
      match("Poke-Mi", "2161 Zeier Rd #7", "Madison", 43.1250, -89.3050, [rec("Byang Vang", "2161 ZEIER RD", "Madison")]), None)

# a cuisine is no evidence either (common.GENERIC: JAPANESE, KOREAN, FILIPINO, HAWAIIAN, 4 Dec 2026)
state449 = [rec("Yumi Japanese Restaurant", "449 State ST", "Madison", keys=["YUMI JAPANESE"]), rec("Asian Kitchen", "449 State ST", "Madison"),
            rec("Jersey Mike's Subs", "449 State ST", "Madison")]
check("Wasabi Japanese Restaurant & Sushi Bar is not Yumi Japanese Restaurant on JAPANESE alone (449 State St, 3 businesses); Hana still "
      "finds Hana Japanese Restaurant",
      (match("Wasabi Japanese Restaurant & Sushi Bar", "449 State St #G", "Madison", 43.07469, -89.39338, state449),
       match("Hana", "120 E Main St", "Sun Prairie", 43.1830, -89.2130, dane_main)), (None, "Hana Japanese Restaurant"))

try:   # without the listing's own name the rule would refuse every pairing away from the record's street address, silently
    U.official_match(pd.DataFrame([{"k": "MOOYAH", "street": "695 S Grand Ave", "city": "Sun Prairie", "lat": NAN, "lon": NAN}]), pd.DataFrame(dane_main))
    refused = False
except ValueError:
    refused = True
check("official_match asks for the listings' own names, not only their name keys", refused, True)

# ---------------------------------------------------------------- the rule only ever removes a pairing
# without their address words these names look alike ("GRILL" / "GRILL", "DOWNTOWN" / "MARRIOTT DOWNTOWN"), which is no reason to pair
# what the whole names never paired
check("Michigan Grill (633 W Michigan St) is not AVENUE BAR & GRILL (611 W Wisconsin Ave), a block away",
      match("Michigan Grill", "633 W Michigan St", "Milwaukee", 43.0375, -87.9200,
            [rec("AVENUE BAR & GRILL", "611 W WISCONSIN AV", "Milwaukee", 43.0385, -87.9197, keys=["AVENUE BAR", "GRILL", "HOJOP"])]), None)
check("Downtown Cafe (315 E Wisconsin Ave) is not Milwaukee Marriott Downtown (323 E Wisconsin Ave)",
      match("Downtown Cafe", "315 E Wisconsin Ave", "Milwaukee", 43.0388, -87.9075,
            [rec("Milwaukee Marriott Downtown", "323 E Wisconsin AV", "Milwaukee", 43.0388, -87.9072, keys=["MILWAUKEE MARRIOTT DOWNTOWN", "WISCONSIN", "MILWAUKEE HOTEL"])]),
      None)

# ---------------------------------------------------------------- company words (the town_words wisconsin.py passes: common.LEGAL_W)
dash = [rec("Value Food and Liquor", "3160 N 27th ST", "Milwaukee", 43.0760, -87.9470, keys=["VALUE FOOD LIQUOR", "SUNNY SON INVESTMENTS"])]
check("Dashmesh Investment is not Value Food and Liquor, licensee SUNNY SON INVESTMENTS: with the company words passed, and without them",
      (match("Dashmesh Investment", "3160 N 27th St", "Milwaukee", 43.0760, -87.9469, dash, town_words=LEGAL_W),
       match("Dashmesh Investment", "3160 N 27th St", "Milwaukee", 43.0760, -87.9469, dash)), (None, "Value Food and Liquor"))
check("a real name with a company word still pairs (Carson's Prime Steaks and Famous Barbecue, licensee CARSONS RIBS OF MILWAUKEE)",
      match("Carson's Prime Steaks and Famous Barbecue", "301 W Juneau Ave", "Milwaukee", 43.0457, -87.9145,
            [rec("Carson's", "301 W Juneau AV", "Milwaukee", 43.0457, -87.9146, keys=["CARSONS", "CARSONS RIBS MILWAUKEE"])], town_words=LEGAL_W), "Carson's")

# ---------------------------------------------------------------- a venue on its host's record: listed, by the host reason only
museum = [rec("MILWAUKEE ART MUSEUM", "700 N ART MUSEUM DR", "Milwaukee", 43.0400, -87.8971, keys=["MILWAUKEE ART MUSEUM", "CULINAIRE INTERNATIONAL"])] * 3
check("Museum Café is on MILWAUKEE ART MUSEUM's record as a venue of its host (700 N Art Museum Dr), not as the same name",
      pair("Museum Café", "700 N Art Museum Dr", "Milwaukee", 43.0400, -87.8970, museum), ("MILWAUKEE ART MUSEUM", "host"))
check("a host's record at another street address does not take the venue (Milwaukee ChopHouse, 633 N 5th St; Hilton Milwaukee, 509 W Wisconsin Ave)",
      match("Milwaukee ChopHouse", "633 N 5th St", "Milwaukee", 43.0385, -87.9170,
            [rec("Hilton Milwaukee ", "509 W WISCONSIN AV", "Milwaukee", 43.0387, -87.9175, keys=["HILTON MILWAUKEE", "MILWAUKEE CITY CENTER"])]), None)


def host(name, town, records):
    """host_result for a venue in `town`: records {license: (the record's own name, the host's name on it, inspected)}"""
    return U.host_result(name, U.place_words(town), records)


DT = "Doubletree Hotel Madison"
check("a hotel's restaurant shows the result of the hotel's one inspected record (Bistro 525, Doubletree Hotel Madison); none when it has no visit",
      (host("Bistro 525", "Madison", {"PHMDC-7283-1986": (DT, DT, True)}), host("Bistro 525", "Madison", {"PHMDC-7283-1986": (DT, DT, False)})),
      (["PHMDC-7283-1986"], []))
check("made up: a host's record that names another outlet gives the venue nothing, and with two inspected records only one naming the venue does",
      (host("Bistro 525", "Madison", {"A": (DT + " - Pool Bar", DT, True)}),
       host("Bistro 525", "Madison", {"A": (DT + " - Pool Bar", DT, True), "B": (DT + " - Banquet Kitchen", DT, True)}),
       host("Bistro 525", "Madison", {"A": (DT + " - Pool Bar", DT, True), "B": (DT + " - Bistro 525", DT, True)})),
      ([], [], ["B"]))

# ---------------------------------------------------------------- how crowded a record's address is (address_crowd)
check("733 N Milwaukee St's four kitchens count as four businesses each (suite letters and the range 733-737 are one address)",
      U.address_crowd(pd.DataFrame(kitchen)), [4, 4, 4, 4])
check("120 E Main St in three Dane County towns is three addresses; Burke and Town Of Burke are one town; one business's three licenses are one",
      (U.address_crowd(pd.DataFrame(dane_main)), U.address_crowd(pd.DataFrame(burke)), U.address_crowd(pd.DataFrame(museum))),
      ([1, 1, 1], [2, 2], [1, 1, 1]))


# ---------------------------------------------------------------- wisconsin.py's second pass: a license row with no location
def at_address(listing, street, city, record, rstreet, rcity, crowd=1):
    """the row's keys as wisconsin.py passes them: the record's own (official._names) and the row's cleaned name"""
    rkeys = list(dict.fromkeys(_names(record) + [norm_name(record)]))
    return U.pair_at_address(norm_name(listing), listing, street, city, rkeys, record, rstreet, rcity, crowd, LEGAL_W)


check("the street address alone is no evidence: Pub333 (333 Main St, Green Bay) is not Capitol Lakes (333 W Main St, Madison)",
      at_address("Pub333", "333 Main St", "Green Bay", "Capitol Lakes", "333 W Main ST", "Madison"), None)
check("nor Brewer's Two Cafe Coffee House (203 W Wisconsin Ave, Pewaukee) First United Methodist Church (203 Wisconsin Ave, Madison)",
      at_address("Brewer's Two Cafe Coffee House", "203 W Wisconsin Ave", "Pewaukee", "First United Methodist Church", "203 WISCONSIN AVE", "Madison"), None)
check("nor inside Madison: a food hall's stall is not its other stalls (Poke-Mi, Holisac Taste of Africa; Byang Vang, 2161 Zeier Rd, 8 businesses)",
      (at_address("Poke-Mi", "2161 Zeier Rd #7", "Madison", "Byang Vang", "2161 Zeier RD", "Madison", 8),
       at_address("Holisac Taste of Africa", "2161 Zeier Rd #6", "Madison", "Hotco Noodles And Pot", "2161 Zeier RD", "Madison", 8)), (None, None))
check("nor a neighbour in the same building: Arby's is not Jimmy John's (631 Hometown Cir, Verona), Noodles & Company not Domino's Pizza (611)",
      (at_address("Arby's", "631 Hometown Cir", "Verona", "Jimmy John's", "631 HOMETOWN CIR", "Verona", 2),
       at_address("Noodles & Company", "611 Hometown Cir Ste 105", "Verona", "Domino's Pizza", "611 HOMETOWN CIR", "City Of Verona", 3)), (None, None))
check("nor the next tenant where it is the address's one business (Sookie's Veggie Burgers, Mizuno Japanese Cuisine, 260 W Gilman St)",
      at_address("Sookie's Veggie Burgers", "260 W Gilman St", "Madison", "Mizuno Japanese Cuisine", "260 W Gilman ST", "Madison"), None)
check("nor a shared street word (a made-up pair): Monroe Street Framing is not Monroe Street Bistro (1901 Monroe St)",
      at_address("Monroe Street Framing", "1901 Monroe St", "Madison", "Monroe Street Bistro", "1901 Monroe ST", "Madison"), None)
check("the same business at the same address is still found (Noodles & Company, 611 Hometown Cir, 3 businesses)",
      at_address("Noodles & Company", "611 Hometown Cir Ste 105", "Verona", "Noodles & Company", "611 HOMETOWN CIR", "Verona", 3), "name")
check("and one named after its street (State Street Brats, 603 State St)",
      at_address("State Street Brats", "603 State St", "Madison", "State Street Brats", "603 STATE ST", "Madison"), "name")
check("and one whose name is written as one word on the record (Turn Key Supper Club, The Turnkey, 1344 E Washington Ave)",
      at_address("Turn Key Supper Club", "1344 E Washington Ave", "Madison", "The Turnkey", "1344 E Washington AVE", "Madison"), "name")
check("a hotel's restaurant goes on the hotel's row as a venue of its host: Bistro 525, Camp Trippalindee, Tailwinds, The Audrey Kitchen + Bar",
      (at_address("Bistro 525", "525 W Johnson St", "Madison", "Doubletree Hotel Madison", "525 W JOHNSON ST", "Madison"),
       at_address("Camp Trippalindee", "601 Langdon St", "Madison", "Graduate Madison Hotel", "601 Langdon ST", "Madison"),
       at_address("Tailwinds", "4402 E Washington Ave", "Madison", "Madison East Doubletree", "4402 E Washington AVE", "Madison"),
       at_address("The Audrey Kitchen + Bar", "9 E Wilson St", "Madison", "Hilton Madison At Monona Terrace", "9 E WILSON ST", "Madison")),
      ("host", "host", "host", "host"))

# a Dane County row in its licence holder's name: the one business at the listing's address, in the listing's town, and no eatery's name
check("a row in the licence holder's name pairs with the place at its address: Marie's Soul Food (Holmes, Marissa M), Qdoba (Roaring Fork "
      "Llc), Highland Corner Grill (Inntowner Llc), Adamah Neighborhood Table (Hillel Foundation)",
      (at_address("Marie's Soul Food", "1637 Monroe St", "Madison", "Holmes, Marissa M", "1637 Monroe ST", "Madison"),
       at_address("Qdoba Mexican Grill", "2741 University Ave", "Madison", "Roaring Fork Llc", "2741 UNIVERSITY AVE", "Madison"),
       at_address("Highland Corner Grill", "2424 University Ave", "Madison", "Inntowner Llc", "2424 UNIVERSITY AVE", "Madison"),
       at_address("Adamah Neighborhood Table", "611 Langdon St", "Madison", "Hillel Foundation", "611 Langdon ST", "Madison")),
      ("licensee", "licensee", "licensee", "licensee"))
check("so does a trade name with no word of food or of a kind of place (Madison- Gilman ChebaFam, Cheba Hut, 453 W Gilman St)",
      at_address("Madison- Gilman ChebaFam", "453 W Gilman St", "Madison", "Cheba Hut", "453 W Gilman ST", "Madison"), "licensee")
check("not a row that names an eatery or a food business: Mizuno Japanese Cuisine, Bloom Bake Shop (Lallande, 1859 Monroe St), Monona "
      "Catering Llc (Lake Vista Cafe, 1 John Nolen Dr), Madison Cheese Boards (P&P Bakeshop, 2423 University Ave)",
      (at_address("Sookie's Veggie Burgers", "260 W Gilman St", "Madison", "Mizuno Japanese Cuisine", "260 W Gilman ST", "Madison"),
       at_address("Lallande", "1859 Monroe St", "Madison", "Bloom Bake Shop", "1859 Monroe ST", "Madison"),
       at_address("Lake Vista Cafe", "1 John Nolen Dr", "Madison", "Monona Catering Llc", "1 JOHN NOLEN DR", "Madison"),
       at_address("P&P Bakeshop", "2423 University Ave", "Madison", "Madison Cheese Boards", "2423 University AVE", "Madison")),
      (None, None, None, None))
check("not in another town, whatever the row's name: Pub333 in Green Bay and Capitol Lakes in Madison share 333 Main St and no more; "
      "nor Sullivan's in Mineral Point with a Cottage Grove row (303 Commerce)",
      (at_address("Pub333", "333 Main St", "Green Bay", "Capitol Lakes", "333 W Main ST", "Madison"),
       at_address("Pub333", "333 Main St", None, "Capitol Lakes", "333 W Main ST", "Madison"),
       at_address("Sullivan's", "303 Commerce St", "Mineral Point", "Atlantisvalley Foods", "303 COMMERCE PKWY", "Cottage Grove")), (None, None, None))
check("not where the row shares its address with another business: the airport's Mad Town Gastropub and Ssp America Inc (7 businesses); "
      "made up: the Qdoba's row with one neighbour on the license list",
      (at_address("Mad Town Gastropub", "4000 International Ln", "Madison", "Ssp America Inc", "4000 INTERNATIONAL LN", "Madison", 7),
       at_address("Qdoba Mexican Grill", "2741 University Ave", "Madison", "Roaring Fork Llc", "2741 UNIVERSITY AVE", "Madison", 2)), (None, None))
check("the town is the same under either spelling (City Of Verona, Verona; a made-up place and holder)",
      at_address("Made Up Supper Club", "125 S Main St", "Verona", "Doe, Jane Q", "125 S MAIN ST", "City Of Verona"), "licensee")

# ---------------------------------------------------------------- the helpers
check("place_words and without_place",
      (U.without_place("VIA DOWNER", U.place_words("2625 N Downer Ave", "Milwaukee")),
       U.without_place(norm_name("Milk Can Hamburgers Milwaukee To-Go"), U.place_words("733 N Milwaukee St", "Milwaukee")),
       U.without_place("STATE STREET PIZZA PUB", U.place_words("322 W State St", "Milwaukee")),
       U.without_place("PHO LOVERS", U.place_words("5430 N Lovers Lane Rd", "Milwaukee"))),
      ("VIA", "MILK CAN HAMBURGERS TO GO", "PIZZA PUB", "PHO"))
check("loose_words keeps CAFE and RESTAURANT", U.loose_words("Cambridge Café") <= U.loose_words("Restaurant Operations-Cambridge Cafe"), True)

# ---------------------------------------------------------------- the rule's text is California's
# from the street-type table to record_names the file is a copy of ca-eats/pipeline/listings_util.py (sha256 21c1843a...c6c264):
# a change to the rule is made there and copied, never made here
START, END = "# one spelling for street types, so", "def address_crowd(R):"
SHARED = "2dea38fae0a80eedb10b6c1c271950e19051a19753e509e608b23407ea67795b"


def shared_block(path):
    s = open(path, encoding="utf-8").read()
    return s[s.index(START): s.index(END)]


here = os.path.dirname(os.path.abspath(__file__))
mine = shared_block(os.path.join(here, "listings_util.py"))
check("the rule's helpers and word lists are the copy taken from California's file", hashlib.sha256(mine.encode("utf-8")).hexdigest(), SHARED)
ca = os.path.join(here, "..", "..", "ca-eats", "pipeline", "listings_util.py")
if os.path.exists(ca) and shared_block(ca) != mine:
    print("note: California's listings_util.py has moved on from the copy here (no failure: Wisconsin runs the copy it was checked with)")

if fails:
    print(f"FAIL {len(fails)} of {n}:")
    for f in fails:
        print("  " + f)
    sys.exit(1)
print(f"ok: all {n} matching checks pass")
