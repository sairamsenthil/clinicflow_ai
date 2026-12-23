
from sqlalchemy import select

from app.db.session import SessionLocal
from app.models.clinic.clinic import Clinic


def seed_clinic():
    db = SessionLocal()

    try:
        clinic = db.scalar(
            select(Clinic).where(
                Clinic.slug == "smilecare-dental"
            )
        )

        if clinic:
            print("Clinic already exists.")
            print(f"Clinic ID: {clinic.id}")
            return

        clinic = Clinic(
            name="SmileCare Dental Clinic",
            slug="smilecare-dental",
            timezone="Asia/Kolkata",
            is_active=True,
        )

        db.add(clinic)
        db.commit()
        db.refresh(clinic)

        print("Clinic created successfully.")
        print(f"Clinic ID: {clinic.id}")

    except Exception:
        db.rollback()
        raise

    finally:
        db.close()


if __name__ == "__main__":
    seed_clinic()
