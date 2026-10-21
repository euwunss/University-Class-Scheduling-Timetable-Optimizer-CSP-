from typing import Dict, List, Tuple, Set, Optional, Any, Callable

# =============================================================================
# 1. CSP Framework
# =============================================================================

class CSP:
    """
    Represent a Constraint Satisfaction Problem.
    - variables: list of variable names.
    - domains: dict mapping variable -> list of allowable values.
    - neighbors: dict mapping variable -> set of neighboring variables.
    - constraints: binary constraint function (var1, val1, var2, val2) -> bool.
    """
    def __init__(
        self,
        variables: List[str],
        domains: Dict[str, List[Any]],
        neighbors: Dict[str, Set[str]],
        constraints: Callable[[str, Any, str, Any], bool]
    ):
        self.variables = variables
        self.domains = {v: list(domains[v]) for v in variables}
        self.neighbors = {v: set(neighbors.get(v, [])) for v in variables}
        self.constraints = constraints
        self.initial_domains = {v: list(domains[v]) for v in variables}
        self.nassigns = 0
        self.nodes_expanded = 0
        self.backtracks = 0

    def assign(self, var: str, val: Any, assignment: Dict[str, Any]) -> None:
        """Assign a value to a variable and record assignment count."""
        assignment[var] = val
        self.nassigns += 1

    def unassign(self, var: str, assignment: Dict[str, Any]) -> None:
        """Remove a variable from assignment."""
        if var in assignment:
            del assignment[var]

    def nconflicts(self, var: str, val: Any, assignment: Dict[str, Any]) -> int:
        """Count how many assigned neighbors conflict with (var = val)."""
        count = 0
        for neighbor in self.neighbors.get(var, []):
            if neighbor in assignment:
                if not self.constraints(var, val, neighbor, assignment[neighbor]):
                    count += 1
        return count

    def is_consistent(self, var: str, val: Any, assignment: Dict[str, Any]) -> bool:
        """Return True if (var = val) satisfies all constraints with assigned neighbors."""
        return self.nconflicts(var, val, assignment) == 0

    def prune(self, var: str, value: Any, removals: Optional[List[Tuple[str, Any]]]) -> None:
        """Rule out value from domain of var and record removal."""
        if value in self.domains[var]:
            self.domains[var].remove(value)
            if removals is not None:
                removals.append((var, value))

    def restore(self, removals: List[Tuple[str, Any]]) -> None:
        """Undo all domain prunings in removals list."""
        while removals:
            var, val = removals.pop()
            self.domains[var].append(val)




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

    return CSP(variables, domains, neighbors, scheduling_constraints)