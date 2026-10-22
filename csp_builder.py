from typing import Dict, List, Tuple, Set, Optional, Any, Callable
from csp import CSP

# Helper function to check course-room compatability
def room_type_compatible(course, room):
    context = course["scheduling_context"].lower()
    room_type = room["room_type"].lower()

    # Lab sections
    if context.startswith("lab/section"):
        if room_type in ("computer lab", "classroom / lab"):
            return True

        # Allow rooms mentioned for this course
        mentioned_rooms = [
            r.strip()
            for r in course["rooms_mentioned"].split(";")
        ]

        return room["room_id"] in mentioned_rooms

    return True


# Helper function to check instructors availability for a given time slot
def instructor_is_available(instructor, slot_id):
    unavailable = instructor.get("unavailable_slots", "")

    unavailable_slots = [
        s.strip()
        for s in unavailable.split(";")
        if s.strip()
    ]

    return slot_id not in unavailable_slots

# Helper function to check time overlap between two courses
def time_slots_overlap(slot1, slot2, slot_lookup):
    time1 = slot_lookup[slot1]
    time2 = slot_lookup[slot2]

    # Classes on different days cannot overlap
    if time1["day"] != time2["day"]:
        return False

    # There is interval overlap when one course begins before the other one ended
    return (
        time1["start_time"] < time2["end_time"]
        and time2["start_time"] < time1["end_time"]
    )


# Formulate the Scheduling CSP
def build_scheduling_csp(courses, rooms, time_slots, instructors, cohorts, constraints) -> CSP:
    """Construct CSP for the Scheduling Problem with unary room pruning."""
    variables = []

    for course in courses:
        course_id = course["course_id"]
        variables.append(course_id)
    
    # Map each course to its listed instructors
    course_instructors = {}

    # Map each course to the cohort that require it
    course_cohorts = {}

    for instructor in instructors:
        taught_courses = [
            cid.strip()
            for cid in instructor["courses"].split(";")
            if cid.strip()
        ]

        for cid in taught_courses:
            if cid not in course_instructors:
                course_instructors[cid] = []

            course_instructors[cid].append(instructor)

    # Build Domains with Unary Constraints
    domains: Dict[str, List[Tuple[str, str]]] = {}

    for course in courses:
        course_id = course["course_id"]
        dom = []

        cohort_sizes = []

        for cohort in cohorts:
            # Find mandatory courses
            mandatory_courses = [
                            cid.strip()
                            for cid in cohort["mandatory_courses"].split(";")
                        ]

            if course_id in mandatory_courses:
                cohort_sizes.append(int(cohort["size"]))

                if course_id not in course_cohorts:
                    course_cohorts[course_id] = set()

                course_cohorts[course_id].add(cohort["cohort_id"]) 

        if cohort_sizes:
            estimate_enrollment = sum(cohort_sizes)
        else:
            # Assumption: enrollment is not provided for this course
            estimate_enrollment = 30

        for room in rooms:

            # Unary Constraint: testing center cannot be used for regular classes
            if room["room_id"] == "LAB 254":
                continue

            # Unary Constraint: room must be available
            if room["available_for_regular_classes"] != "Yes":
                continue

            # Unary Constraint: room must have enough seats
            if int(room["scheduling_capacity"]) < estimate_enrollment:
                continue

            # Unary Constraint: room type must be compatible
            if not room_type_compatible(course, room):
                continue
            
            for slot in time_slots:
                room_id = room["room_id"]
                slot_id = slot["slot_id"]

                # Unary Constraint: instructor must be available
                assigned_instructors = course_instructors.get(course_id, [])

                # Skip time slot if at least one instructor is unavailable
                if any(
                    not instructor_is_available(instructor, slot_id)
                    for instructor in assigned_instructors
                ):
                    continue

                dom.append((room_id, slot_id))

                        
        domains[course_id] = dom

    # Build Constraint Graph Neighbors
    neighbors: Dict[str, Set[str]] = {
        course_id: {other_id for other_id in variables
                    if other_id != course_id}
        for course_id in variables
    }

    # Efficient slot lookup
    slot_lookup = {
        slot["slot_id"]: slot
        for slot in time_slots
    }

    # Binary Constraint Function
    def scheduling_constraints(course1: str, value1: Tuple[str, str], course2: str, value2: Tuple[str, str]) -> bool:
        room1, slot1 = value1
        room2, slot2 = value2

        # Check time overlap between two courses
        overlap = time_slots_overlap(slot1, slot2, slot_lookup)

        # Binary Constraint: no room double-booking
        if (room1 == room2) and overlap:
            return False

        # Binary Constraint: no instructor double-booking
        instructors1 = {i["instructor_id"] for i in course_instructors.get(course1, [])}
        instructors2 = {i["instructor_id"] for i in course_instructors.get(course2, [])}

        if instructors1.intersection(instructors2) and overlap:
            return False

        # Binary Constraint: no student cohort clash
        cohorts1 = course_cohorts.get(course1, set())
        cohorts2 = course_cohorts.get(course2, set())

        if cohorts1.intersection(cohorts2) and overlap:
            return False

        return True

    csp = CSP(variables, domains, neighbors, scheduling_constraints)

    # Data used to make MRV, LCV and Forward Checking faster
    csp.meta = {
        "course_instructors": {
            cid: {i["instructor_id"] for i in course_instructors.get(cid, [])}
            for cid in variables
        },
        "course_cohorts": {cid: course_cohorts.get(cid, set()) for cid in variables},
        "overlapping_slots": {
            sid: {other for other in slot_lookup
                  if time_slots_overlap(sid, other, slot_lookup)}
            for sid in slot_lookup
        },
        "enrollments": {},
        "preferred_rooms": {},
        "rooms": {r["room_id"]: r for r in rooms}
    }
    for course in courses:
        cid = course["course_id"]
        sizes = [int(cohort["size"]) for cohort in cohorts
                 if cid in [x.strip() for x in cohort["mandatory_courses"].split(";")]]
        csp.meta["enrollments"][cid] = sum(sizes) if sizes else 30
        csp.meta["preferred_rooms"][cid] = {
            rid.strip() for rid in course.get("rooms_mentioned", "").split(";")
            if rid.strip()
        }
    return csp