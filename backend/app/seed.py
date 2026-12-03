"""Demo seed data: 15 kirana items, 4 regulars, shop profile and starting history."""
from __future__ import annotations

SEED_SHOP = {
    "name": "శ్రీ లక్ష్మి కిరాణా స్టోర్స్",
    "gstin": "36ABCDE1234F1Z5",
    "phone": "9876543210",
    "address": "మెయిన్ రోడ్, తెనాలి, గుంటూరు జిల్లా, ఆంధ్రప్రదేశ్",
    "showGst": True,
}

SEED_ITEMS = [
    {
        "nameTe": "చక్కెర",
        "nameEn": "Sugar",
        "aliases": ["షుగర్", "సుగర్", "పంచదార", "చీని", "sugar", "sugar 1kg"],
        "unit": "kg",
        "pricePaise": 4600,
        "taxRate": 5,
    },
    {
        "nameTe": "సోనా మసూరి బియ్యం",
        "nameEn": "Sona Masoori Rice",
        "aliases": ["బియ్యం", "బియ్యము", "రైస్", "rice", "సోనా మసూరి", "sona masoori"],
        "unit": "kg",
        "pricePaise": 6200,
        "taxRate": 5,
    },
    {
        "nameTe": "తూర్ పప్పు",
        "nameEn": "Toor Dal",
        "aliases": ["పప్పు", "కంది పప్పు", "దాల్", "dal", "toor dal"],
        "unit": "kg",
        "pricePaise": 14000,
        "taxRate": 5,
    },
    {
        "nameTe": "గోధుమ పిండి",
        "nameEn": "Wheat Flour",
        "aliases": ["పిండి", "ఆటా", "atta", "wheat flour", "మైదా"],
        "unit": "kg",
        "pricePaise": 5500,
        "taxRate": 5,
    },
    {
        "nameTe": "ఆయిల్ ప్యాకెట్",
        "nameEn": "Sunflower Oil 1L",
        "aliases": ["ఆయిల్", "నూనె ప్యాకెట్", "oil packet", "sunflower oil", "oil"],
        "unit": "packet",
        "pricePaise": 13500,
        "taxRate": 5,
    },
    {
        "nameTe": "టీ ప్యాకెట్",
        "nameEn": "Tea 250g",
        "aliases": ["టీ", "టీ పొడి", "tea", "tea packet", "రెడ్ లేబుల్"],
        "unit": "packet",
        "pricePaise": 14000,
        "taxRate": 5,
    },
    {
        "nameTe": "పాలు",
        "nameEn": "Milk 500ml",
        "aliases": ["పాలు", "పాల ప్యాకెట్", "milk", "అమూల్", "amul"],
        "unit": "packet",
        "pricePaise": 2800,
        "taxRate": 0,
    },
    {
        "nameTe": "పార్లే-జీ బిస్కెట్",
        "nameEn": "Parle-G Biscuit",
        "aliases": ["బిస్కెట్", "బిస్కెట్లు", "biscuit", "parle", "పార్లే", "గ్లూకోస్"],
        "unit": "packet",
        "pricePaise": 1000,
        "taxRate": 18,
    },
    {
        "nameTe": "లైఫ్‌బాయ్ సబ్బు",
        "nameEn": "Lifebuoy Soap",
        "aliases": ["సబ్బు", "సబ్బులు", "soap", "lifebuoy", "లైఫ్‌బాయ్"],
        "unit": "pc",
        "pricePaise": 4200,
        "taxRate": 18,
    },
    {
        "nameTe": "సర్ఫ్ డిటర్జెంట్",
        "nameEn": "Surf Detergent 1kg",
        "aliases": ["సర్ఫ్", "డిటర్జెంట్", "detergent", "surf", "సర్ఫ్ పౌడర్"],
        "unit": "packet",
        "pricePaise": 11000,
        "taxRate": 18,
    },
    {
        "nameTe": "వంట నూనె",
        "nameEn": "Cooking Oil 1L",
        "aliases": ["నూనె", "వంట నూనె", "cooking oil", "oil 1 litre", "సన్‌ఫ్లవర్ నూనె"],
        "unit": "litre",
        "pricePaise": 16500,
        "taxRate": 5,
    },
    {
        "nameTe": "టాటా ఉప్పు",
        "nameEn": "Tata Salt 1kg",
        "aliases": ["ఉప్పు", "salt", "tata salt", "టాటా"],
        "unit": "packet",
        "pricePaise": 2500,
        "taxRate": 0,
    },
    {
        "nameTe": "చిల్లీ పొడి",
        "nameEn": "Chilli Powder 100g",
        "aliases": ["మసాలా", "కారం", "చిల్లీ పొడి", "chilli powder", "మిరపకాయ పొడి", "కారప్పొడి"],
        "unit": "packet",
        "pricePaise": 4500,
        "taxRate": 5,
    },
    {
        "nameTe": "కోల్‌గేట్ టూత్‌పేస్ట్",
        "nameEn": "Colgate Toothpaste",
        "aliases": ["టూత్‌పేస్ట్", "toothpaste", "colgate", "కోల్‌గేట్"],
        "unit": "pc",
        "pricePaise": 9500,
        "taxRate": 18,
    },
    {
        "nameTe": "కోక్ 750ml",
        "nameEn": "Coke 750ml",
        "aliases": ["కోక్", "శీతల పానీయం", "cold drink", "coke", "pepsi", "కూల్ డ్రింక్"],
        "unit": "pc",
        "pricePaise": 4000,
        "taxRate": 28,
    },
]

# రమేష్ and రమేశ్ are separate regulars on purpose: the ambiguity demo is real.
SEED_CUSTOMERS = [
    {"name": "రమేష్", "phone": "9848012345", "openingBalancePaise": 120000},
    {"name": "రమేశ్", "phone": "9866144556", "openingBalancePaise": 45000},
    {"name": "సూరజ్", "phone": "9000123456", "openingBalancePaise": 0},
    {"name": "లక్ష్మి", "phone": "9440077881", "openingBalancePaise": 260000},
]

# (customer index, [(item index, qty)], mode, days ago, transcript) — oldest first.
SEED_HISTORY = [
    (0, [(7, 3), (14, 2)], "udhar", 9, None),
    (3, [(10, 1), (13, 1)], "cash", 3, None),
    (1, [(1, 5), (11, 1)], "udhar", 1, None),
    (0, [(0, 2), (4, 1)], "udhar", 0, "రమేష్ గారికి రెండు కిలోల చక్కెర, ఒక ఆయిల్ ప్యాకెట్ బాకీలో వేయండి"),
    (2, [(2, 0.5), (5, 2)], "cash", 0, "సూరజ్‌కి 500 గ్రాముల పప్పు, రెండు టీ ప్యాకెట్లు నగదు బిల్లు చేయి"),
]

SEED_PAYMENTS = [
    (0, 30000, 2, "నగదు చెల్లింపు"),
    (3, 50000, 4, "UPI చెల్లింపు"),
]

SEED_PURCHASES = [(500000, 1, "సరుకు కొనుగోలు")]
