# train_data.py
# Labeled dataset of water issue reports used to train the AI classifier.
# Each row: (report text, issue_type, severity)

data = [
    # ---------------- CONTAMINATION ----------------
    ("The water coming from our tap is brown and smells very bad", "Contamination", "Critical"),
    ("Tap water has a foul smell, looks yellowish today", "Contamination", "Critical"),
    ("Water is muddy and unsafe to drink in our locality", "Contamination", "Critical"),
    ("My children fell sick after drinking water from the tank", "Contamination", "Critical"),
    ("Several people in our street got diarrhea after drinking tap water", "Contamination", "Critical"),
    ("Water tastes chemical and strange, worried it is contaminated", "Contamination", "High"),
    ("Found small worms in the water tank supply", "Contamination", "Critical"),
    ("The water has a strange color since yesterday morning", "Contamination", "High"),
    ("Public well water looks contaminated with oil residue", "Contamination", "High"),
    ("Water smells like rotten eggs near the community tank", "Contamination", "High"),
    ("Borewell water turned cloudy and has bad odor", "Contamination", "High"),
    ("Drinking water tank has algae growing inside it", "Contamination", "Medium"),
    ("Black sludge coming out of tap along with water", "Contamination", "Critical"),
    ("Tap water yellow and smells of chemicals, please test urgently", "Contamination", "Critical"),
    ("Extremely bad smell from water tank, entire street complaining, kids unwell", "Contamination", "Critical"),

    # ---------------- SEWAGE MIXING ----------------
    ("There is sewage mixing into our drinking water supply", "Sewage Mixing", "Critical"),
    ("Drainage water is leaking into the main water pipeline", "Sewage Mixing", "Critical"),
    ("Black dirty water mixed with sewage smell coming from tap", "Sewage Mixing", "Critical"),
    ("Urgent! Sewage water entering our drinking water line, health risk", "Sewage Mixing", "Critical"),
    ("Drain overflow mixing with street water pipeline during rains", "Sewage Mixing", "High"),
    ("Sewage water mixing with our drinking water tank, very bad smell", "Sewage Mixing", "Critical"),

    # ---------------- LEAKAGE ----------------
    ("There is a major pipe burst near the main road wasting a lot of water", "Leakage", "High"),
    ("Water pipeline is leaking continuously near our society gate", "Leakage", "Medium"),
    ("Underground pipe leakage causing waterlogging on the street", "Leakage", "Medium"),
    ("Small leak in the water pipe near my house, slow drip", "Leakage", "Low"),
    ("Water tank overflow valve is broken and wasting water daily", "Leakage", "Medium"),
    ("Main supply pipe cracked, water flooding the street", "Leakage", "High"),
    ("Leaking municipal pipeline has been wasting water for a week", "Leakage", "Medium"),
    ("Hydrant valve is broken and leaking water continuously", "Leakage", "Medium"),
    ("Pipe joint near the park is leaking slowly", "Leakage", "Low"),
    ("Water meter is leaking outside our house", "Leakage", "Low"),
    ("Pipe burst flooding the entire road since morning, huge water wastage", "Leakage", "High"),
    ("Minor drip from pipe joint, not urgent but should be fixed", "Leakage", "Low"),
    ("Water pipeline broke during road construction work, leaking heavily", "Leakage", "High"),

    # ---------------- SUPPLY SHORTAGE ----------------
    ("No water supply in our area for the past three days", "Supply Shortage", "High"),
    ("Water comes only for 10 minutes a day, not enough for the family", "Supply Shortage", "High"),
    ("Our locality has not received water supply this week", "Supply Shortage", "High"),
    ("Low water pressure, barely any water reaches our floor", "Supply Shortage", "Medium"),
    ("Water tanker did not arrive as scheduled today", "Supply Shortage", "Medium"),
    ("Irregular water supply timing causing problems for daily chores", "Supply Shortage", "Medium"),
    ("Water supply stopped suddenly this morning with no notice", "Supply Shortage", "High"),
    ("Borewell has dried up, no alternate water source provided", "Supply Shortage", "High"),
    ("Water pressure too low to fill overhead tank", "Supply Shortage", "Low"),
    ("Summer water shortage, need more frequent tanker visits", "Supply Shortage", "Medium"),
    ("No water for five days now, tanker also not coming", "Supply Shortage", "Critical"),
    ("Only getting water every alternate day now, big inconvenience", "Supply Shortage", "Medium"),
    ("Water supply timing changed without informing residents", "Supply Shortage", "Low"),

    # ---------------- INFRASTRUCTURE DAMAGE ----------------
    ("Water tank cover is broken and open, dust and insects falling in", "Infrastructure Damage", "Medium"),
    ("Public tap handle is broken, water keeps running and wasting", "Infrastructure Damage", "Medium"),
    ("Community water tank structure has cracks developing", "Infrastructure Damage", "High"),
    ("Manhole cover near water line is broken, unsafe for pedestrians", "Infrastructure Damage", "Medium"),
    ("Old rusted pipes need replacement, water has metallic taste", "Infrastructure Damage", "Medium"),
    ("Water filtration plant equipment looks damaged and unused", "Infrastructure Damage", "Medium"),
    ("Public handpump is broken and unusable", "Infrastructure Damage", "Low"),
    ("Storage tank ladder is broken making maintenance difficult", "Infrastructure Damage", "Low"),
    ("Tank lid missing for weeks, mosquitoes breeding inside", "Infrastructure Damage", "Medium"),
    ("Old water tank rusted badly, water tastes metallic and unsafe", "Infrastructure Damage", "High"),

    # ---------------- OTHER ----------------
    ("Want to know the schedule of water supply in our area", "Other", "Low"),
    ("Requesting a new water connection for our new house", "Other", "Low"),
    ("Asking about the procedure to pay water bill online", "Other", "Low"),
    ("Need information on water quality testing services nearby", "Other", "Low"),
    ("Suggestion to add more public taps in our colony", "Other", "Low"),
    ("Asking how to apply for a borewell permission", "Other", "Low"),
    ("General query about water conservation tips for home", "Other", "Low"),
    ("Want feedback form for water department services", "Other", "Low"),
    ("Just want to confirm next week's maintenance schedule", "Other", "Low"),
    ("Would like to give feedback about the new water app", "Other", "Low"),
]

if __name__ == "__main__":
    print(f"Total training samples: {len(data)}")
