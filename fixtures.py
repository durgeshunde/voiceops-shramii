"""All names and conversations are synthetic. Index = slot * 3 + technician."""

TIMES = ["09:00", "11:00", "14:00", "16:00"]
TECHS = ["Kabir Rao", "Isha Singh", "Rohan Das"]
PEOPLE = [
    ("Anaya Shah", "Fridge", "1", "My fridge is not cooling, near Rose Park, 9 am."),
    ("Dev Nair", "Washer", "1", "वॉशिंग मशीन से पानी टपक रहा है, मंदिर के पास, सुबह 9 बजे।"),
    ("Meera Joshi", "AC", "2", ""),
    ("Arjun Sen", "Oven", "1", "Burning smell from my oven, near Lake Road, 11 am."),
    (
        "Tara Roy",
        "Fridge",
        "1",
        "Fridge is noisy, beside Metro Gate, 11 am. Can I pay by UPI?",
    ),
    ("Neil Jain", "AC", "1", "AC is leaking, near Lotus Mall, 11 am."),
    ("Riya Dev", "Washer", "3", "Washer will not spin, near West Gate, 4 pm."),
    ("Aman Ali", "Fridge", "1", "फ्रिज ठंडा नहीं कर रहा, स्कूल के पास, दोपहर 2 बजे।"),
    ("Sara Paul", "AC", "", ""),
    ("Om Patil", "Oven", "1", "Oven not heating, opposite Central Bank, 4 pm."),
]
QUEUE = [
    ("Kavya Soni", "AC"),
    ("Jay Bose", "Fridge"),
    ("Nina Mehta", "Washer"),
    ("Zoya Khan", "Oven"),
]
# Tests replace the 09:00 visit on a fresh day. 11:00 has no vacancy.
CASES = [
    ("Wrong key", "7", "", "retry"),
    ("No answer", "", "", "retry"),
    ("Changed mind", "1", "Actually, I will not be home", "review"),
    ("Vague timing", "3", "Come sometime after lunch, maybe", "review"),
    ("Full slot", "3", "Fridge leaking, near Green Park, 11 am.", "review"),
    ("Safety alert", "1", "There is a burning smell from the appliance", "urgent"),
    ("Unknown price", "1", "How much will the repair cost?", "review"),
    ("Opt out", "1", "Do not call me again", "blocked"),
]
