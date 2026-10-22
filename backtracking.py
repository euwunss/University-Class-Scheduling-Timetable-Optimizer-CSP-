"""
backtracking.py

Constraint Satisfaction Problem (CSP) framework, standard backtracking search,
and heuristic improvements (MRV, Degree heuristic, LCV, Forward Checking, AC-3).

"""

from typing import Dict, List, Tuple, Set, Optional, Any, Callable
from collections import Counter, defaultdict
from csp import CSP

# =============================================================================
# 1. Variable & Value Ordering Heuristics
# =============================================================================

def first_unassigned_variable(assignment: Dict[str, Any], csp: CSP) -> Optional[str]:
    """Default variable ordering: first unassigned variable in variable list."""
    for var in csp.variables:
        if var not in assignment:
            return var
    return None


def unordered_domain_values(var: str, assignment: Dict[str, Any], csp: CSP) -> List[Any]:
    """Default value ordering: return domain values as defined."""
    return list(csp.domains[var])


def mrv(assignment: Dict[str, Any], csp: CSP) -> Optional[str]:
    """
    Minimum Remaining Values (MRV / Most Constrained Variable) with Degree Heuristic tie-breaker.
    Selects unassigned variable with the fewest remaining legal values.
    """
    unassigned = [v for v in csp.variables if v not in assignment]
    if not unassigned:
        return None

    def num_legal_values(v: str) -> int:
        return sum(1 for val in csp.domains[v] if csp.is_consistent(v, val, assignment))

    def degree(v: str) -> int:
        return sum(1 for neighbor in csp.neighbors[v] if neighbor not in assignment)

    return min(unassigned, key=lambda v: (num_legal_values(v), -degree(v)))


def lcv(var: str, assignment: Dict[str, Any], csp: CSP) -> List[Any]:
    """
    Least Constraining Value (LCV) heuristic.
    Orders values by fewest conflicts caused in unassigned neighbors' domains.
    """
    def count_conflicts(val: Any) -> int:
        conflicts = 0
        for neighbor in csp.neighbors[var]:
            if neighbor not in assignment:
                for n_val in csp.domains[neighbor]:
                    if not csp.constraints(var, val, neighbor, n_val):
                        conflicts += 1
        return conflicts

    return sorted(csp.domains[var], key=count_conflicts)


# =============================================================================
# 2. Inference & Constraint Propagation (Forward Checking, AC-3)
# =============================================================================

def forward_checking(csp: CSP, var: str, value: Any, assignment: Dict[str, Any],
                     removals: Optional[List[Tuple[str, Any]]] = None) -> bool:
    """
    Forward Checking inference.
    Prunes incompatible values from unassigned neighbors.
    Returns False if any neighbor domain becomes empty.
    """
    for neighbor in csp.neighbors[var]:
        if neighbor not in assignment:
            for n_val in list(csp.domains[neighbor]):
                if not csp.constraints(var, value, neighbor, n_val):
                    csp.prune(neighbor, n_val, removals)

            if not csp.domains[neighbor]:
                return False
    return True


def revise(csp: CSP, Xi: str, Xj: str, removals: Optional[List[Tuple[str, Any]]] = None) -> bool:
    """Return True if we revise domain of Xi to make arc (Xi, Xj) consistent."""
    revised = False
    for x in list(csp.domains[Xi]):
        if not any(csp.constraints(Xi, x, Xj, y) for y in csp.domains[Xj]):
            csp.prune(Xi, x, removals)
            revised = True
    return revised


def ac3(csp: CSP, queue: Optional[List[Tuple[str, str]]] = None,
        removals: Optional[List[Tuple[str, Any]]] = None) -> bool:
    """
    AC-3 (Arc Consistency Algorithm #3).
    Enforces arc consistency across all constraint arcs in the queue.
    """
    if queue is None:
        queue = [(Xi, Xk) for Xi in csp.variables for Xk in csp.neighbors[Xi]]

    while queue:
        Xi, Xj = queue.pop(0)
        if revise(csp, Xi, Xj, removals):
            if not csp.domains[Xi]:
                return False
            for Xk in csp.neighbors[Xi]:
                if Xk != Xj:
                    queue.append((Xk, Xi))
    return True


# =============================================================================
# 3. Backtracking Search Solvers
# =============================================================================

def backtracking_search(
    csp: CSP,
    select_unassigned_variable: Callable[[Dict[str, Any], CSP], Optional[str]] = first_unassigned_variable,
    order_domain_values: Callable[[str, Dict[str, Any], CSP], List[Any]] = unordered_domain_values
) -> Optional[Dict[str, Any]]:
    """Standard recursive Backtracking Search."""
    csp.nodes_expanded = 0
    csp.backtracks = 0

    def backtrack(assignment: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        csp.nodes_expanded += 1
        if len(assignment) == len(csp.variables):
            return assignment

        var = select_unassigned_variable(assignment, csp)
        if var is None:
            return assignment

        for val in order_domain_values(var, assignment, csp):
            if csp.is_consistent(var, val, assignment):
                csp.assign(var, val, assignment)
                result = backtrack(assignment)
                if result is not None:
                    return result
                csp.unassign(var, assignment)
                csp.backtracks += 1

        return None

    return backtrack({})


def backtracking_search_heuristics(
    csp: CSP,
    select_unassigned_variable: Callable = mrv,
    order_domain_values: Callable = lcv,
    inference: Callable = forward_checking
) -> Optional[Dict[str, Any]]:
    """
    Heuristic-enhanced Backtracking Search with MRV, LCV, and Forward Checking / AC-3.
    """
    csp.nodes_expanded = 0
    csp.backtracks = 0

    def backtrack(assignment: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        csp.nodes_expanded += 1
        if len(assignment) == len(csp.variables):
            return assignment

        var = select_unassigned_variable(assignment, csp)
        if var is None:
            return assignment

        for val in order_domain_values(var, assignment, csp):
            if csp.is_consistent(var, val, assignment):
                csp.assign(var, val, assignment)
                removals: List[Tuple[str, Any]] = []
                if inference(csp, var, val, assignment, removals):
                    result = backtrack(assignment)
                    if result is not None:
                        return result
                csp.restore(removals)
                csp.unassign(var, assignment)
                csp.backtracks += 1

        return None

    return backtrack({})

# Optimized full-dataset MRV, Degree, exact LCV and Forward Checking
def backtracking_search_heuristics_optimized(csp, max_nodes=25000):
    domains = {v: list(csp.domains[v]) for v in csp.variables}
    assignment = {}
    meta = csp.meta
    instructors = meta["course_instructors"]
    cohorts = meta["course_cohorts"]
    overlaps = meta["overlapping_slots"]

    csp.nodes_expanded = 0
    csp.backtracks = 0

    # MRV + Degree Heuristic
    def choose_variable():
        unassigned = [v for v in csp.variables if v not in assignment]
        return min(unassigned, key=lambda v: (
            len(domains[v]),
            -sum(n not in assignment for n in csp.neighbors[v])
        ))

    # LCV: Choose values that remove the fewest options
    def order_values(var):
        slot_counts = Counter()
        room_counts = Counter()

        for neighbor in csp.neighbors[var]:
            if neighbor in assignment:
                continue

            shared = (instructors[var].intersection(instructors[neighbor])
                      or cohorts[var].intersection(cohorts[neighbor]))

            for room, slot in domains[neighbor]:
                for s in overlaps[slot]:
                    if shared:
                        slot_counts[s] += 1
                    else:
                        room_counts[(room, s)] += 1

        def cost(value):
            room, slot = value
            capacity = int(meta["rooms"][room]["scheduling_capacity"])
            unused = capacity - meta["enrollments"][var]
            preferred = meta["preferred_rooms"][var]

            return (
                slot_counts[slot] + room_counts[(room, slot)],
                max(0, unused - 30),
                0 if not preferred or room in preferred else 1,
                room, slot
            )

        return sorted(domains[var], key=cost)

    def search():
        csp.nodes_expanded += 1

        if csp.nodes_expanded > max_nodes:
            return None

        if len(assignment) == len(csp.variables):
            return dict(assignment)

        var = choose_variable()

        for value in order_values(var):
            if not csp.is_consistent(var, value, assignment):
                continue

            csp.assign(var, value, assignment)
            saved = {}
            valid = True

            # Forward Checking
            for neighbor in csp.neighbors[var]:
                if neighbor in assignment:
                    continue

                new_domain = [
                    v for v in domains[neighbor]
                    if csp.constraints(var, value, neighbor, v)
                ]

                if len(new_domain) != len(domains[neighbor]):
                    saved[neighbor] = domains[neighbor]
                    domains[neighbor] = new_domain

                if not new_domain:
                    valid = False
                    break

            if valid:
                result = search()
                if result is not None:
                    return result

            # Undo changes if assignment did not work
            for neighbor, old_domain in saved.items():
                domains[neighbor] = old_domain

            csp.unassign(var, assignment)
            csp.backtracks += 1

            if csp.nodes_expanded > max_nodes:
                break

        return None

    return search()
