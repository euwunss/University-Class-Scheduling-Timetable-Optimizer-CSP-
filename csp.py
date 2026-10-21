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





# Formulate the Scheduling CSP
def build_scheduling_csp(courses, rooms, time_slots, instructors, cohorts, constraints) -> CSP:
    """Construct CSP for the Scheduling Problem with unary room pruning."""
    variables = []

    for course in courses:
        course_id = course["course_id"]
        variables.append(course_id)

    # Build Domains with Unary Room-Type Constraints
    domains: Dict[str, List[Tuple[str, str]]] = {}

    for course in courses:
        course_id = course["course_id"]
        dom = []

        for room in rooms:

            if room["available_for_regular_classes"] != "Yes":
                continue

            for slot in time_slots:
                room_id = room["room_id"]
                slot_id = slot["slot_id"]
                dom.append((room_id, slot_id))
            
        domains[course_id] = dom

    # Reduce the legal values in the domains using Unary Room-Type Constraints

    # Unary Constraint: Room Capacity


    print("Total variables:", len(variables))
    print("CS 101 domain size:", len(domains["CS 101"]))
    print("First five choices:", domains["CS 101"][:5])

        

    print(len(variables))