"""
localsearch.py

Generic Local Search algorithms for Constraint Satisfaction Problems (CSP).
Self-contained with no domain-specific logic.
"""

import random
from typing import Dict, Any, Optional, List
from csp import CSP


def min_conflicts(csp: CSP, max_steps: int = 1000, initial_assignment: Optional[Dict[str, Any]] = None, score_function=None) -> Optional[Dict[str, Any]]:
    """
    Min-Conflicts Local Search Algorithm for generic CSPs.

    Arguments:
        csp: A CSP instance with variables, domains, neighbors, and constraints.
        max_steps: Maximum number of repair steps to attempt.
        initial_assignment: Optional starting complete assignment (dict mapping var -> val).

    Returns:
        A complete assignment satisfying all constraints if found, or the current state upon reaching max_steps.

    With score_function, start from a complete and consistent timetable and repeatedly repair a course
    with a positive soft penalty without breaking hard rules.
    Without score_function, keep the original behavior.
    """
    current: Dict[str, Any] = {}
    if initial_assignment:
        current = dict(initial_assignment)
    else:
        for var in csp.variables:
            current[var] = random.choice(csp.domains[var])

    # Original hard-conflict Min-Conflicts 
    if score_function is None:
        for step in range(max_steps):
            conflicted = [var for var in csp.variables if csp.nconflicts(var, current[var], current) > 0]
            if not conflicted:
                return current

            var = random.choice(conflicted)
            min_conf = float("inf")
            best_vals: List[Any] = []
            for val in csp.domains[var]:
                conf = csp.nconflicts(var, val, current)
                if conf < min_conf:
                    min_conf = conf
                    best_vals = [val]
                elif conf == min_conf:
                    best_vals.append(val)

            current[var] = random.choice(best_vals)

        return current

    # Make sure all courses are scheduled
    if len(current) != len(csp.variables):
        raise ValueError("Soft Min-Conflicts requires a complete initial assignment")

    current_score = score_function(current)

    # Find how much penalty each course adds
    penalties = {}

    for course in csp.variables:
        old_value = current.pop(course)
        penalties[course] = current_score - score_function(current)
        current[course] = old_value

    for step in range(max_steps):
        # Find courses that add a penalty
        conflicted = []

        for course in csp.variables:
            if penalties[course] > 0:
                conflicted.append(course)

        if not conflicted:
            break

        # Pick a random course to improve
        course = random.choice(conflicted)
        old_value = current.pop(course)
        best_value = old_value
        best_score = current_score

        # Try other rooms at the same time
        candidates = []

        for value in csp.domains[course]:
            if value[1] == old_value[1] and value != old_value:
                candidates.append(value)

        # Also try 20 random assignments at different times
        other_times = []

        for value in csp.domains[course]:
            if value[1] != old_value[1]:
                other_times.append(value)

        candidates += random.sample(other_times, min(20, len(other_times)))
        random.shuffle(candidates)

        # Find the assignment with the lowest penalty
        for value in candidates:
            if not csp.is_consistent(course, value, current):
                continue

            current[course] = value
            new_score = score_function(current)

            if new_score < best_score:
                best_score = new_score
                best_value = value

            del current[course]

        # Assign the best value found
        current[course] = best_value

        if best_score < current_score:
            current_score = best_score

            # Update penalties after changing the timetable
            for c in csp.variables:
                old = current.pop(c)
                penalties[c] = current_score - score_function(current)
                current[c] = old

    return current
