import asyncio
import csv
import glob
import os
import pprint
from collections import defaultdict
from datetime import date, datetime, time, timezone

import requests
import tomlkit
from aw_client import ActivityWatchClient
from openai import AsyncOpenAI


# --- Configuration Loading ---
def load_config():
    """Loads the config.toml file from the project root."""
    try:
        with open("config.toml", "rb") as f:
            return tomlkit.load(f)
    except FileNotFoundError:
        print(
            "ERROR: config.toml not found. Please ensure it exists in the project root."
        )
        exit(1)
    except Exception as e:
        print(f"ERROR: Could not parse config.toml: {e}")
        exit(1)


CONFIG = load_config()

# --- Constants from Config ---
MIN_DURATION_SECONDS = CONFIG.get("settings", {}).get("min_duration_seconds", 60)


def sum_breaks(hours_str: list[str]) -> str:
    """Sums breaks and converts a string of hours (as float) into hh:mm format, rounded to nearest 5 minutes."""
    if not hours_str:
        return "00:00"
    try:
        # Replace comma with dot for float conversion

        hours_float = sum([float(hours.replace(",", ".")) for hours in hours_str])
        total_minutes = hours_float * 60

        # Round to nearest 5 minutes
        rounded_minutes = round(total_minutes / 5) * 5

        hours, mins = divmod(rounded_minutes, 60)
        return f"{int(hours):02d}:{int(mins):02d}"
    except (ValueError, TypeError):
        return "00:00"  # Return default value if conversion fails


def round_time_to_5_minutes(time_str: str) -> str:
    """Rounds a time string (HH:MM) to the nearest 5 minutes."""
    if not time_str:
        return ""
    try:
        # Handle potential seconds in time string
        if ":" in time_str and len(time_str.split(":")) > 2:
            dt = datetime.strptime(time_str, "%H:%M:%S")
        else:
            dt = datetime.strptime(time_str, "%H:%M")

        # Round to nearest 5 minutes
        minutes = round(dt.minute / 5) * 5

        hour_offset = minutes // 60
        final_minutes = minutes % 60

        final_hour = (dt.hour + hour_offset) % 24

        dt = dt.replace(hour=final_hour, minute=final_minutes, second=0)

        return dt.strftime("%H:%M")
    except ValueError:
        return time_str  # Return original if format is wrong


def get_daily_activities(target_date: date) -> list[dict]:
    """
    Fetches and processes activity events from ActivityWatch for a given date.
    """
    client = ActivityWatchClient("wtime-core")

    start_time = datetime.combine(target_date, time.min, tzinfo=timezone.utc)
    end_time = datetime.combine(target_date, time.max, tzinfo=timezone.utc)

    aggregated_activities = defaultdict(
        lambda: {"duration_seconds": 0, "source": "unknown"}
    )
    available_buckets = client.get_buckets()
    print(f"Available ActivityWatch buckets: {available_buckets.keys()}")

    print(f"Fetching and processing activities for {target_date.isoformat()}...")

    for bucket_id, bucket in available_buckets.items():
        source_name = "unknown"
        if bucket_id.startswith("aw-watcher-window"):
            source_name = "window"
        elif bucket_id.startswith("aw-watcher-afk"):
            source_name = "afk"
        elif bucket_id.startswith("aw-watcher-vscode"):
            source_name = "vscode"
        elif bucket_id.startswith("aw-watcher-web"):
            source_name = "browser"
        elif bucket_id.startswith("aw-watcher-tmux"):
            source_name = "tmux"
        # Add more specific checks if needed, e.g., for 'aw-stopwatch'
        elif bucket_id.startswith("aw-stopwatch"):
            source_name = "stopwatch"

        try:
            events = client.get_events(
                bucket_id=bucket_id, start=start_time, end=end_time
            )
            if not events:
                continue

            for event in events:
                duration = event.duration.total_seconds()
                # Round duration to nearest 5 minutes (300 seconds)
                rounded_duration = round(duration / 300) * 300

                if rounded_duration < MIN_DURATION_SECONDS:
                    continue

                app = event.data.get("app", "").lower()
                title = event.data.get("title", "").strip()

                if source_name == "vscode":
                    if "code" not in app:
                        continue

                if not title:
                    continue

                aggregated_activities[title]["duration_seconds"] += rounded_duration
                aggregated_activities[title]["source"] = source_name

        except Exception as e:
            print(f"  - Could not fetch events from {bucket_id}: {e}")

    result_list = [
        {"title": title, **data} for title, data in aggregated_activities.items()
    ]
    result_list.sort(key=lambda x: x["duration_seconds"], reverse=True)
    return result_list


async def categorize_activities_with_llm(
    activities: list[dict], projects: list[str]
) -> str:
    """
    Categorizes a list of activities into projects using a local LLM.
    """
    print("\n--- Sending data to LLM for categorization ---")

    llm_config = CONFIG.get("services", {})
    base_url = os.environ.get(
        "LLM_BASE_URL", llm_config.get("llm_base_url", "http://localhost:1234/v1")
    )
    api_key = llm_config.get("llm_api_key", "not-needed")
    model = llm_config.get("llm_model", "local-model")

    try:
        client = AsyncOpenAI(base_url=base_url, api_key=api_key)
        activities_str = pprint.pformat(activities)

        system_prompt = """
        You are an expert assistant for a software developer. Your task is to categorize a list of daily activities into a predefined list of projects.
        The user will provide a list of projects and a list of activities. Each activity has a title, a duration in seconds, and a source (tmux, vscode, browser).
        Analyze the activities and assign them to the most relevant projects from the list.
        Your goal is to return a comma-separated list of the top 2 projects worked on during the day, ordered by total time spent.

        Follow these rules for categorization:
        1.  **Strict Project Adherence**: You MUST only use project names from the provided list. Do not invent new project names.
        2.  **Prioritize tmux**: Activities from 'tmux' are the highest priority and represent the most important development work. Start your analysis with these.
        3.  **Conditional Browser Analysis**: Only analyze 'browser' activities if the total time spent in 'tmux' is less than 4 hours (14400 seconds).
        4.  **Unambiguous Browser Assignment**: Assign browser activities to a project only if the relationship is clear and unambiguous.
        5.  **Consider Time Ratio**: When assigning projects, consider the time spent on each activity relative to the total time.
        6.  **VSCode**: 'vscode' activities are also important indicators of development work.
        """

        user_prompt = f"""
        Here are the projects:
        {projects}

        Here is the list of activities for the day:
        {activities_str}

        Based on this data, what are the top 2 projects for the day? Please provide the answer as a simple comma-separated string (e.g., "Project A, Project B").
        """

        completion = await client.chat.completions.create(
            model=model,
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
            temperature=0.2,
        )
        return completion.choices[0].message.content.strip()
    except Exception as e:
        print(f"  -> ERROR: Could not connect to LLM server at {base_url}")
        print(
            f"  -> Make sure LM Studio is running and the correct model '{model}' is loaded."
        )
        return f"Error: LLM connection failed - {e}"


async def process_timesheet_csv(
    input_path: str, output_path: str, projects: list[str], skip_llm: bool = False
):
    """
    Reads a timesheet CSV, enriches it with categorized activities, and writes a new CSV.
    """
    print(f"Starting CSV processing...\nInput: {input_path}\nOutput: {output_path}")

    output_dir = os.path.dirname(output_path)
    if not os.path.exists(output_dir):
        os.makedirs(output_dir)

    with open(input_path, mode="r", encoding="utf-8") as infile:
        reader = csv.DictReader(infile, delimiter=";")
        rows = list(reader)

    llm_results = []
    if not skip_llm:
        tasks = []
        for row in rows:
            if not row.get("Datum") or not row["Datum"].strip():
                tasks.append(asyncio.sleep(0, result=""))
                continue

            absence = row.get("Abwesenheitstyp", "").lower()
            if (
                "urlaub" in absence
                or "krank" in absence
                or not (row["Kommt 1"] and row["Geht 1"])
            ):
                tasks.append(asyncio.sleep(0, result=""))
                continue

            try:
                target_date = datetime.strptime(row["Datum"], "%d.%m.%y").date()
                activities = get_daily_activities(target_date)
                if activities:
                    tasks.append(categorize_activities_with_llm(activities, projects))
                else:
                    tasks.append(
                        asyncio.sleep(0, result="")
                    )  # No activities, return empty string
            except (ValueError, TypeError) as e:
                print(f"- Could not process date {row['Datum']}: {e}")
                tasks.append(asyncio.sleep(0, result=""))  # Error, return empty string
        llm_results = await asyncio.gather(*tasks)

    with open(output_path, mode="w", encoding="utf-8", newline="") as outfile:
        fieldnames = ["Datum", "Kommt 1", "Geht 1", "Pause", "Code", "Bemerkungen"]
        writer = csv.DictWriter(outfile, fieldnames=fieldnames, delimiter=";")
        writer.writeheader()

        llm_result_index = 0
        for row in rows:
            new_row = {
                "Datum": row["Datum"],
                "Kommt 1": round_time_to_5_minutes(row.get("Startzeit", "")),
                "Geht 1": round_time_to_5_minutes(row.get("Endzeit", "")),
                "Pause": sum_breaks(
                    [row.get("Pause", ""), row.get("Timer-Lücken", "")]
                ),
                "Code": "",
                "Bemerkungen": "",
            }

            absence = row.get("Abwesenheitstyp", "").lower()
            if "urlaub" in absence:
                new_row["Code"] = "U"
            elif "krank" in absence:
                new_row["Code"] = "K"
            elif new_row["Kommt 1"] and new_row["Geht 1"]:
                if llm_result_index < len(llm_results):
                    new_row["Bemerkungen"] = llm_results[llm_result_index]
                    llm_result_index += 1

            writer.writerow(new_row)

    print("\nCSV processing finished successfully!")


if __name__ == "__main__":
    # ... (rest of the file is unchanged)
    pass
