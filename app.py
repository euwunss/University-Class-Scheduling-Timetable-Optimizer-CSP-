"""
UIC CS 411 Project 2: University Class Scheduling (CSP) - Main Entry Point

Instructions for Students:
1. You have complete flexibility in how you design your project folder structure, classes, and helper modules.
2. Implement your scheduling logic inside or called from `studentscheduler()`.
3. Your scheduler should read data dynamically from `data_dir` (default: 'data').
   - If we change or replace the datasets in `data/`, your solution should still work dynamically.
4. Your scheduler must generate the final timetable and save it as `<studentid>_timetable.csv` inside `output_dir` (default: 'data').
5. The function `studentscheduler()` must return the path to the created CSV file.
6. In your report and video presentation, explain how your project directory and architecture are built.
"""

import os
import re
import csv
import sys

# TODO: Import your custom modules, solvers, or constraint models here.
# Example: from my_scheduler.csp import CSPSolver

from data_loader import load_csv
from csp_builder import build_scheduling_csp
from backtracking import backtracking_search, backtracking_search_heuristics_optimized
from soft_constraints import evaluate_soft_penalties
from localsearch import min_conflicts

def get_student_id():
    """
    Helper function to extract your UID (netID) from report.md.
    Alternatively, you may specify your student ID directly.
    """
    report_path = os.path.join(os.path.dirname(__file__), 'report.md')
    if os.path.exists(report_path):
        try:
            with open(report_path, 'r', encoding='utf-8') as f:
                content = f.read()
                # Check for UID (netID) or NetID or UIN
                match = re.search(r'-\s*\*\*UID \(netID\):\*\*\s*(.*)', content, re.IGNORECASE)
                if not match:
                    match = re.search(r'-\s*\*\*UIN:\*\*\s*(.*)', content, re.IGNORECASE)
                if match:
                    val = match.group(1).strip()
                    if val and not (val.startswith('[') and val.endswith(']')):
                        return re.sub(r'[^a-zA-Z0-9_-]', '_', val)
        except Exception:
            pass
    return "student"

def studentscheduler(data_dir="data", output_dir="data", student_id=None):
    """
    Main entry point for generating university course schedule.

    Args:
        data_dir (str): Directory containing input CSV files (e.g. courses.csv, rooms.csv, instructors.csv, time_slots.csv, student_cohorts.csv).
        output_dir (str): Directory where the output '<studentid>_timetable.csv' will be saved.
        student_id (str, optional): The student ID to use in filename. Defaults to student ID in report.md.

    Returns:
        str: Path to the generated '<studentid>_timetable.csv' file.
    """
    if student_id is None:
        student_id = get_student_id()

    os.makedirs(output_dir, exist_ok=True)
    output_filename = f"{student_id}_timetable.csv"
    output_path = os.path.join(output_dir, output_filename)

    # =========================================================================
    # TODO: Implement your CSP / Local Search scheduling solution below.
    #
    # 1. Load data from data_dir (e.g., courses.csv, instructors.csv, rooms.csv, time_slots.csv, student_cohorts.csv).
    # 2. Formulate CSP variables, domains, hard constraints, and soft constraints.
    # 3. Solve the schedule using Backtracking (MRV, LCV, Forward Checking) and/or Local Search.
    # 4. Save the resulting schedule to `output_path`.
    #
    # Expected CSV columns (recommended):
    # course_id, room_id, slot_id, instructor_id, cohort_id, day, start_time, end_time
    # =========================================================================

    courses = load_csv(os.path.join(data_dir, 'courses.csv'))
    instructors = load_csv(os.path.join(data_dir, 'instructors.csv'))
    rooms = load_csv(os.path.join(data_dir, 'rooms.csv'))
    time_slots = load_csv(os.path.join(data_dir, 'time_slots.csv'))
    cohorts = load_csv(os.path.join(data_dir, 'student_cohorts.csv'))
    constraints = load_csv(os.path.join(data_dir, 'constraints.csv'))

    # print("Courses:", len(courses))
    # print("Instructors:", len(instructors))
    # print("Rooms:", len(rooms))
    # print("Time slots:", len(time_slots))
    # print("Cohorts:", len(cohorts))
    # print("Constraints:", len(constraints))

    csp = build_scheduling_csp(courses, rooms, time_slots, instructors, cohorts, constraints)

    # Solve the CSP using backtracking
    print("Starting backtracking search...")
    if "--heuristic" in sys.argv:
        print("Running full CSP with MRV, exact LCV and Forward Checking...")
        solution = backtracking_search_heuristics_optimized(csp)
    else:
        solution = backtracking_search(csp)

    if solution is None:
        print("No valid timetable found.")
    else:
        print("Solution found!")
        print("Courses scheduled:", len(solution))
        print("Nodes expanded:", csp.nodes_expanded)
        print("Backtracks:", csp.backtracks)
    
    if solution is None:
        raise RuntimeError("No valid timetable found.")

    # Optimize soft constraints while satisfying hard constraints
    score = lambda timetable: evaluate_soft_penalties(
        timetable, courses, rooms, instructors, cohorts, time_slots
    )
    before = score(solution)
    print("Soft penalty before Local Search:", before)
    solution = min_conflicts(csp, max_steps=250, initial_assignment=solution, score_function=score)
    after = score(solution)
    print("Soft penalty after Local Search:", after)

    # Create slot lookup
    slot_lookup = {
        slot["slot_id"]: slot
        for slot in time_slots
    }

    # Write timetable to CSV
    with open(output_path, "w", newline="") as file:
        writer = csv.writer(file)

        writer.writerow([
            "course_id",
            "room_id",
            "slot_id",
            "instructor_id",
            "cohort_id",
            "day",
            "start_time",
            "end_time"
        ])

        for course_id, (room_id, slot_id) in sorted(
            solution.items(),
            key=lambda item: (
                int("".join(c for c in item[0] if c.isdigit())), item[0]
            )
        ):
            slot = slot_lookup[slot_id]

            # Find instructors teaching this course
            instructor_ids = []

            for instructor in instructors:
                taught = [c.strip() for c in instructor["courses"].split(";")]

                if course_id in taught:
                    instructor_ids.append(instructor["instructor_id"])

            # Find cohorts that require this course
            cohort_ids = []

            for cohort in cohorts:
                mandatory = [c.strip() for c in cohort["mandatory_courses"].split(";")]

                if course_id in mandatory:
                    cohort_ids.append(cohort["cohort_id"])

            writer.writerow([
                course_id,
                room_id,
                slot_id,
                ";".join(instructor_ids),
                ";".join(cohort_ids),
                slot["day"],
                slot["start_time"],
                slot["end_time"]
            ])

    return output_path

if __name__ == "__main__":
    generated_file = studentscheduler()
    print(f"Timetable generation completed. Output file: {generated_file}")
