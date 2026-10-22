"""
Soft penalties for the university timetable optimizer.
Functions calculate penalties and do not enforce hard constraints.
"""

# Soft Constraint: Room Utilization Fit
def room_utilization_penalty(room_capacity, enrollment):
    unused_seats = room_capacity - enrollment
    return 0 if unused_seats <= 30 else 5

# Soft Constraint: Instructor Preferences
def instructor_preference_penalty(instructor, slot_id):
    preferred = instructor.get("preferred_slots", "")

    # No preference means no penalty
    if not preferred.strip():
        return 0

    preferred_slots = [s.strip() for s in preferred.split(";")]

    return 0 if slot_id in preferred_slots else 10

# Soft Constraint: Preferred room assignments
def preferred_room_penalty(room_id, preferred_room):
    return 0 if room_id == preferred_room else 10

def course_room_preference_penalty(course_id, room_id):
    if course_id == "CS 427":
        return preferred_room_penalty(room_id, "RESEARCH 206")
    if course_id == "CS 107":
        return preferred_room_penalty(room_id, "CAMPUS-CTR 137")
    if course_id in ("CS 440", "CS 442"):
        return preferred_room_penalty(room_id, "CAMPUS-CTR 240")
    
    return 0

# Soft Constraint: Computer Lab Suitability
def computer_lab_penalty(course, room):
    context = course.get("scheduling_context", "").lower()
    room_type = room.get("room_type", "").lower()
    notes = room.get("scheduling_notes", "").lower()

    if "computer lab" in context:
        if "computer lab" not in room_type and "computer lab" not in notes:
            return 10
        
    return 0

# Soft Constraint: Activity Room Suitability
def activity_room_penalty(course, room):
    context = course.get("scheduling_context", "").lower()
    room_type = room.get("room_type", "").lower()
    notes = room.get("scheduling_notes", "").lower()

    if "lecture" in context:
        if any(t in room_type for t in ("classroom", "lecture hall", "auditorium")):
            return 0
    if "discussion" in context:
        if "classroom" in room_type or "seminar" in notes:
            return 0
    if "lab" in context:
        if "lab" in room_type or "lab" in notes:
            return 0
    if "seminar" in context:
        if "classroom" in room_type or "seminar" in notes:
            return 0
    if "specialized" in context:
        if "specialized" in room_type or "graduate" in notes:
            return 0

    # No penalty if activity is not recognized
    if not any(t in context for t in ("lecture", "discussion", "lab", "seminar", "specialized")):
        return 0

    return 10

# Soft Constraint: Historical Placement
def historical_room_penalty(course, room_id):
    # Use mentioned rooms as approximation of historical placement
    mentioned = course.get("rooms_mentioned", "")

    # No penalty if no mentioned rooms
    if not mentioned.strip():
        return 0

    rooms = [r.strip() for r in mentioned.split(";")]

    return 0 if room_id in rooms else 10


# Soft Constraint: Discussion Capacity Balance
def discussion_balance_penalty(section_enrollments):
    if len(section_enrollments) < 2:
        return 0

    return max(section_enrollments) - min(section_enrollments)

# Convert time to minutes
def time_to_minutes(time):
    hours, minutes = time.split(":")
    return int(hours) * 60 + int(minutes)

# Soft Constraints: Student Dead Hours, Consecutive Session Fatigue, Campus Transit
def daily_schedule_penalties(course_ids, solution, slot_lookup, room_lookup):
    days = {}

    for course_id in course_ids:
        if course_id not in solution:
            continue

        room_id, slot_id = solution[course_id]
        slot = slot_lookup[slot_id]
        day = slot["day"]

        if day not in days:
            days[day] = []
        days[day].append((slot["start_time"], slot["end_time"], room_id))

    gaps = 0
    fatigue = 0
    transit = 0

    for sessions in days.values():
        sessions.sort()  # sort by start time
        consecutive = 1

        for i in range(1, len(sessions)):
            previous = sessions[i - 1]
            current = sessions[i]
            gap = time_to_minutes(current[0]) - time_to_minutes(previous[1])

            # Penalize gaps longer than 1 hour
            if gap > 60:
                gaps += 8

            # Penalize more than two back-to-back classes
            if 0 <= gap <= 15:
                consecutive += 1
                if consecutive > 2:
                    fatigue += 12

                # Penalize consecutive classes in different buildings
                building1 = room_lookup[previous[2]]["building"]
                building2 = room_lookup[current[2]]["building"]
                if building1 != building2:
                    transit += 6
            else:
                consecutive = 1

    return gaps + fatigue + transit

# Calculate Soft Constraint Penalty Evaluation
def evaluate_soft_penalties(solution, courses, rooms, instructors, cohorts, time_slots):
    course_lookup = {c["course_id"]: c for c in courses}
    room_lookup = {r["room_id"]: r for r in rooms}
    slot_lookup = {s["slot_id"]: s for s in time_slots}

    enrollments = {}
    for course_id in solution:
        enrollment = 0
        for cohort in cohorts:
            mandatory = [c.strip() for c in cohort["mandatory_courses"].split(";")]
            if course_id in mandatory:
                enrollment += int(cohort["size"])
        enrollments[course_id] = enrollment if enrollment > 0 else 30

    total = 0
    for course_id, (room_id, slot_id) in solution.items():
        course = course_lookup[course_id]
        room = room_lookup[room_id]

        total += course_room_preference_penalty(course_id, room_id)  # C006-C008
        total += computer_lab_penalty(course, room)                 # C009
        total += activity_room_penalty(course, room)                # C010
        total += historical_room_penalty(course, room_id)          # C011
        total += room_utilization_penalty(int(room["scheduling_capacity"]), enrollments[course_id]) # C012

        for instructor in instructors:
            taught = [c.strip() for c in instructor["courses"].split(";")]
            if course_id in taught:
                total += instructor_preference_penalty(instructor, slot_id)

    for cohort in cohorts:
        course_ids = [
            c.strip()
            for c in cohort["mandatory_courses"].split(";")
        ]

        total += daily_schedule_penalties(
            course_ids, solution, slot_lookup, room_lookup
        )

    return total