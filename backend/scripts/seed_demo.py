"""Fill a LOCAL development database with simulated demo data so the site isn't empty.

    cd backend
    alembic upgrade head
    RESPONDENT_SECRET=dev-secret python -m scripts.seed_demo

Everything created here is simulated and labelled as such. Do not run it against production.
"""
import random
import uuid
from datetime import datetime, timedelta, timezone

import numpy as np
import pandas as pd

from app.core.config import get_settings
from app.core.db import SessionLocal
from app.core.storage import build_storage
from app.daily_questions import services as dq
from app.datasets.services import create_version
from app.models.tables import DailyQuestion, Dataset, QuestionOption, User

NOTE = "Simulated for demonstration. Not real measurements."


def blank(df: pd.DataFrame, col: str, frac: float, rng: np.random.Generator) -> pd.DataFrame:
    df = df.copy()
    df.loc[rng.random(len(df)) < frac, col] = np.nan
    return df


def build_frames(rng: np.random.Generator):
    n = 420
    cups = rng.poisson(2.4, n)
    age = rng.integers(18, 70, n)
    sleep = np.clip(7.6 - 0.28 * cups + rng.normal(0, 0.9, n), 3, 10).round(1)
    mood = np.clip(5.5 + 0.6 * (sleep - 7) - 0.05 * cups + rng.normal(0, 1.3, n), 1, 10).round(1)
    coffee = pd.DataFrame({
        "age": age, "cups_per_day": cups, "hours_slept": sleep, "mood_score": mood,
        "lives_in": rng.choice(["city", "suburb", "town", "rural"], n, p=[0.45, 0.3, 0.15, 0.1]),
    })
    coffee = blank(coffee, "mood_score", 0.04, rng)

    m = 320
    radius = np.exp(rng.normal(0.5, 0.7, m))
    period = np.exp(rng.normal(3.2, 1.4, m))
    exo = pd.DataFrame({
        "radius_earths": radius.round(2), "orbital_period_days": period.round(1),
        "star_type": rng.choice(["M", "K", "G", "F"], m, p=[0.4, 0.3, 0.2, 0.1]),
        "distance_ly": np.exp(rng.normal(6, 0.9, m)).round(0),
        "temperature_k": np.clip(300 + 2200 / (1 + period / 20) + rng.normal(0, 150, m), 80, 3000).round(0),
    })
    exo = blank(exo, "temperature_k", 0.08, rng)

    def squirrels(k, seed_shift):
        r = np.random.default_rng(100 + seed_shift)
        park = r.choice(["Riverside", "Hilltop", "Old Orchard", "Quarry"], k)
        weight = np.clip(r.normal(520, 70, k) + (park == "Old Orchard") * 40, 300, 800).round(0)
        return pd.DataFrame({
            "park": park, "fur_color": r.choice(["gray", "black", "cinnamon"], k, p=[0.7, 0.15, 0.15]),
            "weight_g": weight, "acorns_cached": np.clip(r.poisson(weight / 40), 0, 40),
        })
    sq1 = squirrels(180, 1)
    sq2 = pd.concat([sq1, squirrels(90, 2)], ignore_index=True)
    sq3 = pd.concat([sq2, squirrels(70, 3)], ignore_index=True)

    k = 600
    city = rng.choice(["Aberdeen", "Bergen", "Cork", "Dunedin", "Eugene"], k)
    base = {"Aberdeen": 70, "Bergen": 190, "Cork": 110, "Dunedin": 85, "Eugene": 120}
    rain = pd.DataFrame({
        "city": city, "month": rng.integers(1, 13, k),
        "rainfall_mm": np.clip([base[c] + rng.normal(0, 30) for c in city], 0, None).round(1),
    })
    rain = blank(rain, "rainfall_mm", 0.03, rng)

    g = 180
    mins = np.clip(rng.normal(28, 7, g), 8, 44).round(0)
    ball = pd.DataFrame({
        "minutes": mins, "points": np.clip(rng.normal(mins * 0.55, 5), 0, 60).round(0),
        "assists": np.clip(rng.poisson(mins / 9), 0, 18), "position": rng.choice(["guard", "forward", "center"], g),
    })

    c = 130
    height = np.clip(rng.normal(55, 20, c), 12, 140).round(1)
    coaster = pd.DataFrame({
        "height_m": height, "top_speed_kmh": np.clip(height * 1.15 + rng.normal(30, 9, c), 30, 190).round(0),
        "material": rng.choice(["steel", "wood"], c, p=[0.85, 0.15]), "inversions": rng.poisson(1.2, c),
    })
    return coffee, exo, (sq1, sq2, sq3), rain, ball, coaster


def main() -> None:
    settings = get_settings()
    storage = build_storage(settings)
    rng = np.random.default_rng(7)
    random.seed(7)
    coffee, exo, (sq1, sq2, sq3), rain, ball, coaster = build_frames(rng)

    with SessionLocal() as db:
        if db.query(Dataset).count():
            print("Database already has datasets; refusing to seed twice.")
            return
        user = User(id=uuid.UUID("00000000-0000-4000-8000-00000000d3a0"), email="demo@example.org", display_name="Demo data")
        db.add(user)
        db.commit()

        specs = [
            ("Simulated coffee, sleep and mood", "Four hundred imagined adults: how much coffee they drink, how long they sleep, and how they say they feel.", "psychology", "CC0-1.0",
             [(coffee, "Initial version")], {"cups_per_day": "Cups of coffee on a typical day", "hours_slept": "Average nightly sleep in hours", "mood_score": "Self-rated mood, 1 (low) to 10 (high)"}),
            ("Simulated exoplanet catalogue", "A made-up survey of planets around other stars, with sizes, orbits and star types.", "astronomy", "CC-BY-4.0",
             [(exo, "Initial version")], {"radius_earths": "Planet radius in Earth radii", "orbital_period_days": "Days to complete one orbit", "temperature_k": "Estimated surface temperature in kelvin"}),
            ("Simulated squirrel census", "Park squirrels counted across three imaginary survey rounds. Each round added animals, so this file has three versions.", "biology", "CC-BY-4.0",
             [(sq1, "First survey round"), (sq2, "Added the second round of 90 animals"), (sq3, "Added the third round of 70 animals")], {"weight_g": "Body weight in grams", "acorns_cached": "Acorns found in the squirrel's cache"}),
            ("Simulated monthly rainfall by city", "Rainfall readings for five imaginary cities across the year.", "environmental_science", "CC0-1.0",
             [(rain, "Initial version")], {"rainfall_mm": "Total rainfall for the month in millimetres"}),
            ("Simulated basketball box scores", "One hundred and eighty player games with minutes, points and assists.", "sports", "CC0-1.0",
             [(ball, "Initial version")], {"minutes": "Minutes played", "points": "Points scored", "assists": "Assists"}),
            ("Simulated roller coasters", "A hundred and thirty coasters with height, speed, material and inversions.", "entertainment", "CC-BY-SA-4.0",
             [(coaster, "Initial version")], {"height_m": "Tallest point in metres", "top_speed_kmh": "Top speed in km/h"}),
        ]
        for title, desc, subject, lic, versions, descs in specs:
            ds = Dataset(
                id=uuid.uuid4(), owner_id=user.id, title=title, description=f"{desc} {NOTE}", source="Generated by the demo seed script",
                methodology="Random numbers drawn from simple statistical models, with a few values deliberately left blank.",
                collection_date=datetime.now(timezone.utc).date(), license=lic, subject=subject, dataset_type="synthetic",
                visibility="public", current_version=0, n_rows=0, n_columns=0,
            )
            for frame, note in versions:
                create_version(db, storage, ds, user, frame.to_csv(index=False).encode(), "data.csv", note, descs, settings)
            db.add(ds)
        db.commit()

        now = datetime.now(timezone.utc)

        def question(prompt, qtype, opens, closes, options=(), lo=None, hi=None, integer=False, vis="after_answer"):
            q = DailyQuestion(
                id=uuid.uuid4(), prompt=prompt, description="", question_type=qtype, numeric_min=lo, numeric_max=hi,
                integer_only=integer or qtype == "rating", opens_at=opens, closes_at=closes, published=True,
                allow_revision=False, allow_anonymous=True, results_visibility=vis, created_by=user.id,
                options=[QuestionOption(id=uuid.uuid4(), position=i, label=l) for i, l in enumerate(options, 1)],
            )
            db.add(q)
            db.flush()
            return q

        def fill(q, n, picker):
            for _ in range(n):
                key = uuid.uuid4().hex + uuid.uuid4().hex
                ids, val = picker(q)
                dq.store_answer(db, q, None, key, random.choice(["account", "anonymous", "anonymous"]), ids, val)

        today = question("Which season do you prefer?", "single_choice", now - timedelta(hours=5), now + timedelta(hours=19),
                         ["Spring", "Summer", "Autumn", "Winter"])
        weights = [0.31, 0.27, 0.32, 0.10]
        fill(today, 212, lambda q: ([random.choices(q.options, weights)[0].id], None))

        study = question("How many hours do you study or work on projects in a typical week?", "numeric",
                         now - timedelta(days=3), now - timedelta(days=2), lo=0, hi=80)
        fill(study, 140, lambda q: (None, float(round(max(0, min(80, random.gauss(14, 8))), 1))))

        pizza = question("How do you feel about pineapple on pizza?", "rating", now - timedelta(days=2), now - timedelta(days=1), lo=1, hi=5)
        fill(pizza, 96, lambda q: (None, float(random.choices([1, 2, 3, 4, 5], [0.24, 0.14, 0.18, 0.2, 0.24])[0])))

        books = question("Which format do you read most?", "single_choice", now - timedelta(days=4), now - timedelta(days=3),
                         ["Paper books", "E-books", "Audiobooks", "I don't read much"])
        fill(books, 77, lambda q: ([random.choices(q.options, [0.5, 0.22, 0.18, 0.1])[0].id], None))
        db.commit()
    print("Seeded 6 simulated datasets and 4 questions.")


if __name__ == "__main__":
    main()
