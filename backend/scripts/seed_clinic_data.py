
from datetime import time
from uuid import UUID

from sqlalchemy import select

from app.db.session import SessionLocal
from app.models.clinic.clinic import Clinic
from app.models.clinic.specialisation import Specialisation
from app.models.clinic.doctor import Doctor
from app.models.clinic.doctor_schedule import DoctorSchedule


CLINIC_ID = UUID(
    "f7246795-f1cb-4dc8-b1d4-eed34e819e15"
)


SPECIALISATIONS = {
    "General Dentistry": "General dental care and oral health.",
    "Orthodontics": "Diagnosis and correction of teeth alignment.",
    "Endodontics": "Treatment of dental pulp and root canal conditions.",
    "Periodontics": "Treatment of gum and supporting tissue conditions.",
    "Oral Surgery": "Surgical procedures involving the mouth and teeth.",
}


DOCTORS = [
    {
        "full_name": "Dr. Arun Kumar",
        "specialisation": "General Dentistry",
        "qualification": "BDS",
        "duration": 30,
    },
    {
        "full_name": "Dr. Priya Sharma",
        "specialisation": "Orthodontics",
        "qualification": "MDS Orthodontics",
        "duration": 45,
    },
    {
        "full_name": "Dr. Karthik Raj",
        "specialisation": "Endodontics",
        "qualification": "MDS Endodontics",
        "duration": 45,
    },
    {
        "full_name": "Dr. Meera Nair",
        "specialisation": "Periodontics",
        "qualification": "MDS Periodontics",
        "duration": 30,
    },
    {
        "full_name": "Dr. Rahul Menon",
        "specialisation": "Oral Surgery",
        "qualification": "MDS Oral Surgery",
        "duration": 60,
    },
]


WEEKLY_SCHEDULE = [
    {
        "weekdays": range(0, 5),
        "start": time(9, 0),
        "end": time(17, 0),
    },
    {
        "weekdays": [5],
        "start": time(9, 0),
        "end": time(13, 0),
    },
]


def seed_clinic_data():
    with SessionLocal() as db:
        with db.begin():

            # Verify clinic
            clinic = db.get(Clinic, CLINIC_ID)

            if clinic is None:
                raise ValueError(
                    "SmileCare clinic was not found."
                )

            if not clinic.is_active:
                raise ValueError(
                    "SmileCare clinic is inactive."
                )

            # Create missing specialisations
            specialisation_map = {}

            for name, description in SPECIALISATIONS.items():

                specialisation = db.scalar(
                    select(Specialisation).where(
                        Specialisation.clinic_id == CLINIC_ID,
                        Specialisation.name == name,
                    )
                )

                if specialisation is None:
                    specialisation = Specialisation(
                        clinic_id=CLINIC_ID,
                        name=name,
                        description=description,
                    )

                    db.add(specialisation)
                    db.flush()

                specialisation_map[name] = specialisation.id

            # Create missing doctors
            doctor_map = {}

            for doctor_data in DOCTORS:

                doctor = db.scalar(
                    select(Doctor).where(
                        Doctor.clinic_id == CLINIC_ID,
                        Doctor.full_name == doctor_data["full_name"],
                    )
                )

                expected_specialisation_id = specialisation_map[
                    doctor_data["specialisation"]
                ]

                if doctor is None:
                    doctor = Doctor(
                        clinic_id=CLINIC_ID,
                        specialisation_id=expected_specialisation_id,
                        full_name=doctor_data["full_name"],
                        qualification=doctor_data["qualification"],
                        appointment_duration_minutes=doctor_data["duration"],
                        is_active=True,
                    )

                    db.add(doctor)
                    db.flush()

                else:
                    if (
                        doctor.specialisation_id
                        != expected_specialisation_id
                        or doctor.appointment_duration_minutes
                        != doctor_data["duration"]
                    ):
                        raise ValueError(
                            f"Existing doctor configuration differs: "
                            f"{doctor.full_name}"
                        )

                doctor_map[doctor.full_name] = doctor

            # Create missing weekly schedules
            for doctor in doctor_map.values():

                for schedule in WEEKLY_SCHEDULE:

                    for weekday in schedule["weekdays"]:

                        existing_schedule = db.scalar(
                            select(DoctorSchedule).where(
                                DoctorSchedule.doctor_id == doctor.id,
                                DoctorSchedule.weekday == weekday,
                                DoctorSchedule.start_time
                                == schedule["start"],
                            )
                        )

                        if existing_schedule is None:
                            db.add(
                                DoctorSchedule(
                                    doctor_id=doctor.id,
                                    weekday=weekday,
                                    start_time=schedule["start"],
                                    end_time=schedule["end"],
                                    is_active=True,
                                )
                            )

                        elif (
                            existing_schedule.end_time != schedule["end"]
                        ):
                            raise ValueError(
                                f"Existing schedule differs for "
                                f"{doctor.full_name}, weekday {weekday}."
                            )

            db.flush()

    print("Clinic seed completed successfully.")
    print("Clinic: SmileCare Dental Clinic")
    print("Specialisations: 5")
    print("Doctors: 5")
    print("Schedules: Monday-Saturday")


if __name__ == "__main__":
    seed_clinic_data()