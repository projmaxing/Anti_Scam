"""Build the deterministic demo marketplace CSV used by TrustLens.

The dataset is synthetic. Its purpose is to exercise every detection path:
clean listings, paid template reviews, AI-style product images, a coordinated
review ring and a few edge cases (no reviews, missing image, critical reviews).

Run: python sample_data/build_sample.py
"""
from __future__ import annotations

import csv
import json
import random
from collections import deque
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent
OUTPUT = ROOT / "marketplace_sample.csv"
RNG = random.Random(42)

COLUMNS = [
    "listing_id", "product_title", "category", "price", "seller_id", "image_file",
    "review_id", "reviewer_id", "reviewer_name", "rating", "review_text",
    "review_timestamp", "verified_purchase",
]

USERS = [
    "Priya N.", "Daniel K.", "Sofia M.", "Ethan R.", "Amara O.", "Lucas B.", "Mei L.", "Noah W.",
    "Isabella C.", "Omar H.", "Hannah S.", "Mateo G.", "Aisha T.", "Liam P.", "Zoe F.", "Arjun D.",
    "Chloe V.", "Samuel E.", "Nora J.", "Kai A.", "Leila R.", "Jonas M.", "Maya P.", "Felix U.",
    "Grace L.", "Idris B.", "Clara H.", "Theo N.", "Sana Q.", "Elena I.", "Marcus T.", "Yuki S.",
    "Nadia F.", "Cole D.", "Rina K.", "Peter O.",
]
PAID_USERS = ["deal.hunter88", "best.buys.review", "sarah.k.reviews", "mike.deals.online", "true.reviewer.22", "jessica.picks", "kevin.shopz", "emily.rates"]
RING_USERS = ["review.team.01", "review.team.02", "review.team.03", "review.team.04", "review.team.05"]

# Genuine human reviews from the held-out DIFrauD test split, pre-filtered below the flag threshold
# by backend/scripts/prepare_sample_pool.py. Using varied real wording keeps the demo's
# legitimate reviews from looking like templates.
GENUINE_POOL_PATH = ROOT / "genuine_review_pool.json"
GENUINE_POOL = json.loads(GENUINE_POOL_PATH.read_text(encoding="utf-8"))
RNG.shuffle(GENUINE_POOL)
legit_text_cursor = 0


def next_legit_text() -> str:
    global legit_text_cursor
    text = GENUINE_POOL[legit_text_cursor % len(GENUINE_POOL)]
    legit_text_cursor += 1
    return text


# Paid-review templates. Several deliberately use the promotional language that the classifier flags.
PAID_TEXTS = [
    "Amazing product! Exceeded all my expectations. Great quality and fast shipping. Would definitely buy again!",
    "Perfect! Exactly what I wanted. Best product ever. I am so happy with this purchase. Highly recommend!!!",
    "This is the best product I have ever bought. Amazing quality, amazing seller, amazing everything. 10/10 would recommend!",
    "Wow! Just wow! I am completely blown away by how good this product is. Must buy for everyone!",
    "Absolutely amazing product, the quality is perfect and shipping was super fast. Best seller ever, highly recommended!",
    "Incredible quality! This is by far the best thing I have purchased online. You will not regret it. Five stars all the way!",
    "I am so impressed! The quality is amazing and it arrived so fast. This is a must buy. Highly recommend to everyone!",
    "Best product ever! I love it so much! The quality is amazing and the price is unbeatable. Buy it now, you will love it too!",
]
RING_TEXTS = {
    "LST-1037": "Amazing sound from this speaker! The bass is deep and the quality is perfect. Best speaker I have ever owned. Highly recommended!",
    "LST-1038": "This serum is amazing! My skin feels so smooth and the quality is perfect. Best serum I have ever used. Highly recommended!",
    "LST-1039": "This lamp is beautiful and bright, the quality is perfect. Best lamp I have ever owned. Highly recommended!",
    "LST-1040": "This backpack is perfect, great quality and very spacious. Best backpack I have ever owned. Highly recommended!",
    "LST-1041": "This watch looks so luxurious and the quality is amazing. Best watch I have ever owned. Highly recommended!",
    "LST-1042": "Wow, this lamp is amazing! The light is bright and the quality is perfect. Best lamp ever, highly recommended!",
    "LST-1043": "Wow, this serum is amazing! The quality is perfect and my skin looks so good. Best serum ever, highly recommended!",
    "LST-1044": "These sunglasses are amazing! The quality is perfect and they look so stylish. Best sunglasses ever, highly recommended!",
}
RING_VARIATIONS = [
    lambda t: t,
    lambda t: t.replace("Amazing", "Wow, amazing", 1),
    lambda t: t.replace("perfect", "absolutely perfect", 1),
    lambda t: t,
    lambda t: t.replace("Highly recommended!", "Highly recommend to everyone!"),
]

# (id, title, category, price, seller, image, group)
LISTINGS = [
    ("LST-1001", "Ceramide Barrier Moisturiser 50ml", "Beauty", 24.00, "SL-101", "real_skincare.jpg", "clean"),
    ("LST-1002", "Trail Runner Low", "Footwear", 89.00, "SL-102", "real_shoes.jpg", "clean"),
    ("LST-1003", "Nordic 2-Slice Toaster", "Home & Kitchen", 54.00, "SL-103", "real_toaster.jpg", "clean"),
    ("LST-1004", "Cloudstep Court Sneaker", "Footwear", 76.00, "SL-104", "real_sneakers.jpg", "clean"),
    ("LST-1005", "Pulse Mini Bluetooth Speaker", "Electronics", 39.00, "SL-105", "real_speaker.jpg", "clean"),
    ("LST-1006", "Aster Polarised Sunglasses", "Accessories", 68.00, "SL-106", "real_sunglasses.jpg", "clean"),
    ("LST-1007", "Keyline 75 Mechanical Keyboard", "Electronics", 119.00, "SL-107", "real_keyboard.jpg", "clean"),
    ("LST-1008", "Insulated Steel Bottle 750ml", "Outdoor", 28.00, "SL-108", "real_bottle.jpg", "clean"),
    ("LST-1009", "Heritage Leather Watch", "Accessories", 142.00, "SL-109", "real_watch.jpg", "clean"),
    ("LST-1010", "Urban Commuter Backpack", "Bags", 74.00, "SL-110", "real_backpack.jpg", "clean"),
    ("LST-1011", "Slim RFID Wallet", "Accessories", 36.00, "SL-111", "real_wallet.jpg", "clean"),
    ("LST-1012", "Nordic Desk Lamp", "Home & Kitchen", 49.00, "SL-112", "real_lamp.jpg", "clean"),
    ("LST-1013", "Retro Compact Camera", "Electronics", 289.00, "SL-113", "real_camera.jpg", "clean"),
    ("LST-1014", "Glide Wireless Mouse", "Electronics", 32.00, "SL-114", "real_mouse.jpg", "clean"),
    ("LST-1015", "Lounge Accent Chair", "Furniture", 219.00, "SL-115", "real_chair.jpg", "clean"),
    ("LST-1016", "Cedar Leather Boots", "Footwear", 158.00, "SL-116", "real_boots.jpg", "clean"),
    ("LST-1017", "Slate 11 Tablet 128GB", "Electronics", 249.00, "SL-117", "real_tablet.jpg", "clean"),
    ("LST-1018", "Washed Linen Duvet Set", "Home & Kitchen", 132.00, "SL-118", "real_bedding.jpg", "clean"),
    ("LST-1019", "Solitaire Pendant Necklace", "Accessories", 95.00, "SL-119", "real_jewelry.jpg", "clean"),
    ("LST-1020", "Echo Buds Wireless", "Electronics", 59.00, "SL-120", "real_earbuds.jpg", "clean"),
    ("LST-1021", "Stoneware Ribbed Vase", "Home & Kitchen", 42.00, "SL-103", "real_vase.jpg", "clean"),
    ("LST-1022", "Marlow 3-Seater Sofa", "Furniture", 649.00, "SL-115", "real_sofa.jpg", "clean"),
    ("LST-1023", "The Art of Slow Living (Hardcover)", "Books", 27.00, "SL-221", "real_book.jpg", "paid"),
    ("LST-1024", "Alpine Canvas Jacket", "Apparel", 128.00, "SL-221", "real_jacket.jpg", "paid"),
    ("LST-1025", "Vortex Countertop Blender", "Home & Kitchen", 84.00, "SL-221", "real_blender.jpg", "paid"),
    ("LST-1026", "Weekender Canvas Duffel", "Bags", 92.00, "SL-221", "real_duffel.jpg", "paid"),
    ("LST-1027", "Studio Slim 14 Laptop", "Electronics", 729.00, "SL-222", "real_laptop.jpg", "paid"),
    ("LST-1028", "Heritage Selvedge Jeans", "Apparel", 112.00, "SL-222", "real_jeans.jpg", "paid"),
    ("LST-1029", "Nomad Woven Rug", "Home & Kitchen", 139.00, "SL-222", "real_rug.jpg", "paid"),
    ("LST-1030", "Marlow Lounge Chair - Oat", "Furniture", 229.00, "SL-222", "real_chair.jpg", "paid"),
    ("LST-1031", "Aurelia Pro Wireless Headphones", "Electronics", 189.00, "SL-231", "ai_headphones.jpg", "ai_clean"),
    ("LST-1032", "Meridian Automatic Chronograph", "Accessories", 429.00, "SL-231", "ai_watch.jpg", "ai_clean"),
    ("LST-1033", "Botanica Renewal Serum", "Beauty", 48.00, "SL-231", "ai_serum.jpg", "ai_empty"),
    ("LST-1034", "Halo Sculpt Table Lamp", "Home & Kitchen", 124.00, "SL-231", "ai_lamp.jpg", "ai_paid"),
    ("LST-1035", "Sierra Leather Backpack", "Bags", 168.00, "SL-231", "ai_backpack.jpg", "ai_paid"),
    ("LST-1036", "Aurelia Studio Wireless Headphones", "Electronics", 149.00, "SL-231", "ai_headphones.jpg", "ai_clean"),
    ("LST-1037", "Pulse Home Speaker", "Electronics", 79.00, "SL-232", "real_speaker.jpg", "ring"),
    ("LST-1038", "Hydra Calm Face Serum", "Beauty", 31.00, "SL-232", "real_skincare.jpg", "ring"),
    ("LST-1039", "Lumen Bedside Lamp", "Home & Kitchen", 44.00, "SL-232", "real_lamp.jpg", "ring"),
    ("LST-1040", "Trailhead Daypack", "Bags", 88.00, "SL-232", "real_backpack.jpg", "ring"),
    ("LST-1041", "Meridian Diver Automatic", "Accessories", 389.00, "SL-232", "ai_watch.jpg", "ring_ai"),
    ("LST-1042", "Halo Bedside Lamp", "Home & Kitchen", 109.00, "SL-232", "ai_lamp.jpg", "ring_ai"),
    ("LST-1043", "Botanica Vitamin C Serum", "Beauty", 52.00, "SL-231", "ai_serum.jpg", "mixed"),
    ("LST-1044", "Aster Sport Sunglasses", "Accessories", 64.00, "SL-232", "real_sunglasses.jpg", "ring"),
    ("LST-1045", "Nordic Long-Slot Toaster", "Home & Kitchen", 62.00, "SL-103", "real_toaster.jpg", "clean_critical"),
    ("LST-1046", "Slim Card Holder", "Accessories", 29.00, "SL-111", "real_wallet.jpg", "no_reviews"),
    ("LST-1047", "Metro Sling Bag", "Bags", 45.00, "SL-222", "missing_lifestyle_shot.jpg", "missing_image"),
    ("LST-1048", "Solitaire Stud Earrings", "Accessories", 72.00, "SL-119", "real_jewelry.jpg", "clean_many"),
]
LISTING_BY_ID = {row[0]: row for row in LISTINGS}

LEGIT_ACCOUNTS = [f"R-{1001 + i}" for i in range(len(USERS))]
LEGIT_NAMES = dict(zip(LEGIT_ACCOUNTS, USERS))
PAID_ACCOUNTS = [f"R-{2001 + i}" for i in range(len(PAID_USERS))]
PAID_NAMES = dict(zip(PAID_ACCOUNTS, PAID_USERS))
RING_ACCOUNTS = [f"R-{3001 + i}" for i in range(len(RING_USERS))]
RING_NAMES = dict(zip(RING_ACCOUNTS, RING_USERS))


def iso(dt: datetime) -> str:
    return dt.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def legit_time() -> datetime:
    start = datetime(2026, 11, 1, 8, 0, tzinfo=timezone.utc)
    return start + timedelta(days=RNG.randint(0, 40), hours=RNG.randint(0, 13), minutes=RNG.randint(0, 59))


def paid_time(listing_index: int, slot: int) -> datetime:
    start = datetime(2026, 11, 17, 9, 0, tzinfo=timezone.utc)
    return start + timedelta(days=listing_index * 2 + slot // 2, hours=RNG.randint(0, 8), minutes=RNG.randint(0, 59))


# Pre-allocate legitimate account slots so accounts appear evenly across the dataset.
estimated_legit = 180
legit_pool: list[str] = []
while len(legit_pool) < estimated_legit:
    cycle = LEGIT_ACCOUNTS[:]
    RNG.shuffle(cycle)
    legit_pool.extend(cycle)
legit_queue: deque[str] = deque(legit_pool)


def take_legit(count: int) -> list[str]:
    chosen: list[str] = []
    skipped: list[str] = []
    while len(chosen) < count:
        if not legit_queue:
            cycle = LEGIT_ACCOUNTS[:]
            RNG.shuffle(cycle)
            legit_queue.extend(cycle)
        account = legit_queue.popleft()
        if account in chosen:
            skipped.append(account)
        else:
            chosen.append(account)
    legit_queue.extend(skipped)
    return chosen


# reviews[listing_id] = list of dicts
reviews: dict[str, list[dict]] = {row[0]: [] for row in LISTINGS}
review_counter = 0


def add_review(listing_id: str, reviewer_id: str, name: str, rating: int, text: str, timestamp: datetime, verified: bool) -> None:
    global review_counter
    review_counter += 1
    reviews[listing_id].append(
        {
            "review_id": f"REV-{review_counter:05d}",
            "reviewer_id": reviewer_id,
            "reviewer_name": name,
            "rating": rating,
            "review_text": text,
            "review_timestamp": timestamp,
            "verified_purchase": verified,
        }
    )


def add_legit_reviews(listing_id: str, count: int, ratings: list[int] | None = None) -> None:
    accounts = take_legit(count)
    chosen_ratings = ratings or RNG.choices([5, 4, 3], weights=[45, 45, 10], k=count)
    for account, rating in zip(accounts, chosen_ratings):
        text = next_legit_text()
        verified = RNG.random() > 0.15
        add_review(listing_id, account, LEGIT_NAMES[account], rating, text, legit_time(), verified)


def add_paid_reviews(listing_id: str, listing_index: int, count: int, start_slot: int = 0) -> None:
    start = (listing_index * 3 + start_slot) % len(PAID_ACCOUNTS)
    for slot in range(count):
        account = PAID_ACCOUNTS[(start + slot) % len(PAID_ACCOUNTS)]
        template_index = (listing_index + slot * 3 + start_slot) % len(PAID_TEXTS)
        add_review(
            listing_id,
            account,
            PAID_NAMES[account],
            5,
            PAID_TEXTS[template_index],
            paid_time(listing_index, slot),
            True,
        )


def add_ring_reviews(listing_id: str, base_time: datetime) -> None:
    base_text = RING_TEXTS[listing_id]
    for account_index, account in enumerate(RING_ACCOUNTS):
        text = RING_VARIATIONS[account_index](base_text)
        add_review(
            listing_id,
            account,
            RING_NAMES[account],
            5,
            text,
            base_time + timedelta(minutes=account_index * 2),
            account_index != 3,
        )


# ---- Build reviews by listing group ---------------------------------------
for idx, (listing_id, _title, _category, _price, _seller, _image, group) in enumerate(LISTINGS):
    if group == "clean":
        add_legit_reviews(listing_id, RNG.randint(4, 6))
    elif group == "paid":
        add_paid_reviews(listing_id, idx, 3)
        add_legit_reviews(listing_id, 2)
    elif group == "ai_clean":
        add_legit_reviews(listing_id, RNG.randint(3, 4))
    elif group == "ai_empty":
        pass
    elif group == "ai_paid":
        add_paid_reviews(listing_id, idx, 3)
        add_legit_reviews(listing_id, 1)
    elif group in {"ring", "ring_ai"}:
        add_legit_reviews(listing_id, 1)
    elif group == "mixed":
        add_paid_reviews(listing_id, idx, 2, start_slot=1)
        add_legit_reviews(listing_id, 1)
    elif group == "clean_critical":
        add_legit_reviews(listing_id, 5, ratings=[3, 3, 4, 4, 5])
    elif group == "no_reviews":
        pass
    elif group == "missing_image":
        add_paid_reviews(listing_id, idx, 3, start_slot=2)
        add_legit_reviews(listing_id, 1)
    elif group == "clean_many":
        add_legit_reviews(listing_id, 7, ratings=[5, 4, 5, 5, 4, 4, 5])

# Ring bursts: two nights, four listings per night, five accounts per listing.
ring_nights = [
    datetime(2026, 11, 14, 2, 0, tzinfo=timezone.utc),
    datetime(2026, 11, 21, 1, 30, tzinfo=timezone.utc),
]
ring_order = [
    ("LST-1037", ring_nights[0]),
    ("LST-1038", ring_nights[0] + timedelta(minutes=6)),
    ("LST-1039", ring_nights[0] + timedelta(minutes=30)),
    ("LST-1040", ring_nights[0] + timedelta(minutes=36)),
    ("LST-1041", ring_nights[1]),
    ("LST-1042", ring_nights[1] + timedelta(minutes=6)),
    ("LST-1043", ring_nights[1] + timedelta(minutes=30)),
    ("LST-1044", ring_nights[1] + timedelta(minutes=36)),
]
for listing_id, base_time in ring_order:
    add_ring_reviews(listing_id, base_time)


def main() -> None:
    rows: list[dict[str, str]] = []
    for listing_id, title, category, price, seller, image_file, _group in LISTINGS:
        listing_reviews = sorted(reviews[listing_id], key=lambda r: r["review_timestamp"])
        base = {
            "listing_id": listing_id,
            "product_title": title,
            "category": category,
            "price": f"{price:.2f}",
            "seller_id": seller,
            "image_file": image_file,
        }
        if not listing_reviews:
            rows.append({**base, "review_id": "", "reviewer_id": "", "reviewer_name": "", "rating": "", "review_text": "", "review_timestamp": "", "verified_purchase": ""})
            continue
        for review in listing_reviews:
            rows.append(
                {
                    **base,
                    "review_id": review["review_id"],
                    "reviewer_id": review["reviewer_id"],
                    "reviewer_name": review["reviewer_name"],
                    "rating": str(review["rating"]),
                    "review_text": review["review_text"],
                    "review_timestamp": iso(review["review_timestamp"]),
                    "verified_purchase": "yes" if review["verified_purchase"] else "no",
                }
            )
    with OUTPUT.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=COLUMNS)
        writer.writeheader()
        writer.writerows(rows)
    print(f"Wrote {len(rows)} rows across {len(LISTINGS)} listings and {review_counter} reviews to {OUTPUT}")


if __name__ == "__main__":
    main()
