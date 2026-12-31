import os
import re
import sys
import random

import nepali_datetime
import requests
from datetime import date, datetime, timedelta, timezone

README_FILE = "README.md"
LOCATION = "Butwal,NP"
OPENWEATHER_API_KEY = os.getenv("OPENWEATHER_API_KEY")
USER_BIRTHDAY_AD = (8, 20)  # August 20

MONTH_NAMES = [
    "Baishakh", "Jestha", "Ashadh", "Shrawan", "Bhadra", "Ashwin",
    "Kartik", "Mangsir", "Poush", "Magh", "Falgun", "Chaitra"
]

# These follow the moon, so they move every year. Each date was the same in two public
# sources. Add the next year here; a year that is missing shows no festival.
FESTIVALS = [
    (date(2027, 5, 20), date(2027, 5, 20), "Buddha Jayanti 🕯️"),
    (date(2027, 10, 6), date(2027, 10, 14), "Dashain Vibes 🪁"),  # Fulpati to Kojagrat Purnima
    (date(2027, 10, 27), date(2027, 10, 31), "Tihar Lights 🪔"),  # Kaag Tihar to Bhai Tika
]


def get_nepali_date(ad_date):
    """Convert an AD date to BS (year, 0-based month, day) using nepali-datetime."""
    bs = nepali_datetime.date.from_datetime_date(ad_date)
    return bs.year, bs.month - 1, bs.day


def check_nepali_context(ad_date):
    bs_year, bs_month, bs_day = get_nepali_date(ad_date.date())

    bs_date_str = f"{bs_day} {MONTH_NAMES[bs_month]}, {bs_year}"

    is_birthday = (ad_date.month == USER_BIRTHDAY_AD[0] and ad_date.day == USER_BIRTHDAY_AD[1])

    is_festival = False
    festival_name = ""

    if bs_month == 0 and bs_day == 1:
        is_festival = True
        festival_name = "Nepali New Year 🎉"
    else:
        for first, last, name in FESTIVALS:
            if first <= ad_date.date() <= last:
                is_festival = True
                festival_name = name

    is_weekend = (ad_date.weekday() == 5)  # Saturday in Nepal
    is_exam_season = (ad_date.month in [11, 12, 1, 4, 5, 6])
    is_student_era = bs_year <= 2085

    return {
        "bs_date": bs_date_str,
        "bs_year": bs_year,
        "is_weekend": is_weekend,
        "is_festival": is_festival,
        "festival_name": festival_name,
        "is_birthday": is_birthday,
        "is_exam_season": is_exam_season,
        "is_student_era": is_student_era,
    }


def get_status_message(hour, context):
    if context["is_birthday"]:
        birthday_lines = [
            "A grateful birthday today 🎂",
            "Birthday reflections and quiet joy 🎈",
            "Another year, another blessing 🙏",
            "Marking the day with gratitude 🌼",
            "A simple birthday celebration today 🕯️",
            "Celebrating life with a thankful heart 🌿",
            "A gentle birthday, full of appreciation ✨",
            "Today is a reminder of grace and growth 🌱",
            "A peaceful birthday and warm wishes 🎉",
            "Taking a moment to honor this special day 🌸",
        ]
        return random.choice(birthday_lines)

    if context["is_festival"]:
        return f"{context['festival_name']} · Celebrating with family"

    if context["is_exam_season"] and context["is_student_era"]:
        exam_lines = [
            "Study hours in progress 📚",
            "Revision time and steady focus ✍️",
            "Preparing notes for upcoming exams 📝",
            "Library mood and calm concentration 📖",
            "Small steps, steady progress 🌱",
            "Practice, patience, and persistence today 🧠",
            "Reviewing concepts one chapter at a time 📘",
            "A disciplined day of preparation 📌",
            "Focused learning with a calm mind 🌿",
            "Staying consistent through exam season ⏳",
        ]
        return random.choice(exam_lines)

    if context["is_weekend"]:
        weekend_lines = [
            "A quiet weekend pace ☕",
            "Catching up on personal work 🛠️",
            "Household chores and light reading 🧹",
            "Taking time to rest and reset 🌿",
            "Simple weekend, peaceful mind 🌤️",
            "Unhurried hours and thoughtful planning 📒",
            "A balanced day of rest and routine 🌼",
            "Weekend calm with small meaningful tasks ✅",
            "Reading, reflection, and a slower rhythm 📖",
            "A gentle pause before the new week 🌙",
        ]
        return random.choice(weekend_lines)

    if context["is_student_era"]:
        time_lines = {
            "morning": [
                "Starting the day with tea and plans ☀️",
                "Morning routine and fresh focus 🌼",
                "A calm beginning to the day 🕊️",
                "Early notes and quiet concentration 📓",
                "Building momentum for the day ahead 🌱",
                "A clear mind for the morning tasks ✨",
                "Simple breakfast, steady priorities 🍞",
                "Morning discipline in motion ⏰",
                "Welcoming the day with purpose 🌅",
                "First session: focus and consistency 📘",
            ],
            "noon": [
                "Midday work in progress 🧾",
                "A brief pause before the next task 🍱",
                "Steady work through the afternoon light 🌤️",
                "Continuing with focus, one task at a time 📌",
                "A balanced midday rhythm ⚖️",
                "Checking progress and adjusting plans 🗂️",
                "Quiet effort through noon hours 🌿",
                "Sustaining momentum with patience ⏳",
                "Simple lunch, then back to work 🍛",
                "Midday discipline and measured progress ✅",
            ],
            "afternoon": [
                "Continuing with today’s priorities 📌",
                "One task at a time, with patience 🌿",
                "Quiet afternoon productivity ✨",
                "Reviewing what’s done and what remains 📋",
                "A careful pace through the afternoon 🧠",
                "Steady work, calm focus, clear intent 🌼",
                "Making progress without hurry 🛤️",
                "Afternoon session: notes and refinement 📝",
                "Composed effort through the day’s middle hours 🌤️",
                "Consistency over speed this afternoon ⏱️",
            ],
            "evening": [
                "Evening study and reflection 🌙",
                "Wrapping up the day’s work 📘",
                "A gentle evening rhythm 🕯️",
                "Review hour before rest begins 📖",
                "Closing tasks with care and clarity ✅",
                "A calm end to a productive day 🌇",
                "Evening focus with fewer distractions 🌌",
                "Final revisions for tomorrow’s goals 🧾",
                "Grateful for today’s progress 🙏",
                "Tidying notes and ending well 📓",
            ],
            "night": [
                "Night session, calm and focused 🌌",
                "Reading and planning for tomorrow 📖",
                "Closing the day with gratitude 🙏",
                "A quieter hour for thoughtful work 🕯️",
                "Reflecting on lessons from today 🌿",
                "Late focus, steady and unhurried ⏳",
                "Completing small tasks before rest ✅",
                "A peaceful night of careful planning 🧭",
                "Gentle progress under the night sky 🌙",
                "Preparing mind and notes for a new day 📘",
            ],
            "midnight": [
                "Late hour—time to rest soon 💤",
                "Lights low, thoughts quiet 🌙",
                "Day complete, mind at ease 🌿",
                "A brief pause before sleep 🛏️",
                "Letting the day settle in silence ✨",
                "Closing the notebook for tonight 📒",
                "Quiet midnight reflections 🕯️",
                "Rest now, continue tomorrow 🌅",
                "A calm ending to a full day 🙏",
                "Midnight calm, gentle reset 🔋",
            ],
        }
    else:
        time_lines = {
            "morning": [
                "Morning planning and clear priorities ☕",
                "Beginning the day with intention 🧭",
                "Steady start, one step at a time 🌅",
                "Reviewing goals before the work begins 📋",
                "Calm focus for the first work block 🌿",
                "A measured start with thoughtful direction ✨",
                "Setting the tone for a productive day ✅",
                "Quiet strategy and careful execution 🧠",
                "Opening hours dedicated to clarity 📌",
                "A disciplined start with purpose 🌼",
            ],
            "noon": [
                "Focused work through midday 🧠",
                "Reviewing progress and next steps 📋",
                "Balanced pace, meaningful work ⚖️",
                "Midday check-in and course correction 🧭",
                "Steady output with mindful attention 🌿",
                "A composed work rhythm through noon ✅",
                "Small wins building into larger progress 📈",
                "Careful review before moving ahead 🔎",
                "Measured effort, clear priorities, calm pace ⏳",
                "Noon block: focus, refinement, continuity 📘",
            ],
            "afternoon": [
                "Working through the afternoon queue 🗂️",
                "Careful execution and review 🔎",
                "Progress built patiently, line by line ✍️",
                "Afternoon session with deliberate focus 🧠",
                "Turning plans into completed tasks ✅",
                "Steady refinement and practical progress 🌱",
                "Resolving details with patience and care 📌",
                "A quiet stretch of meaningful work 🌤️",
                "Maintaining quality and consistency ⚙️",
                "Thoughtful output through the latter hours 🕰️",
            ],
            "evening": [
                "Closing tasks for the day 🌇",
                "A thoughtful evening work block 📚",
                "Finishing well, preparing for tomorrow ✅",
                "Reviewing outcomes before day-end 📋",
                "Evening focus with calm intent 🌙",
                "Final checks and tidy handoff 🧾",
                "A measured close to the workday 🕯️",
                "Documenting progress and next actions 📘",
                "Ending the day with clarity and gratitude 🙏",
                "A gentle wind-down after steady work 🌿",
            ],
            "night": [
                "Quiet hours for deep focus 🌌",
                "Late-night review and cleanup 🧹",
                "Planning ahead with a calm mind 🧠",
                "Night work in a quieter rhythm 🌙",
                "Resolving remaining details with care 🔧",
                "Clear notes for tomorrow’s start 📓",
                "A still hour for careful thinking 🕯️",
                "Finishing touches before rest ✅",
                "Slow, precise progress at day’s end ⏳",
                "Night reflection and next-step planning 🧭",
            ],
            "midnight": [
                "System resting window 💤",
                "Day ended, reset for tomorrow 🔋",
                "A still midnight moment 🌙",
                "Quiet pause before the next day 🌌",
                "Closing the day with calm reflection 🙏",
                "Midnight reset: rest, recover, return 🌿",
                "Stepping away to recharge 🛏️",
                "A peaceful end to today’s efforts ✨",
                "Work complete; stillness begins 🕯️",
                "Night closed with gratitude and rest 🌼",
            ],
        }

    if 5 <= hour < 10:
        slot = "morning"
    elif 10 <= hour < 14:
        slot = "noon"
    elif 14 <= hour < 17:
        slot = "afternoon"
    elif 17 <= hour < 21:
        slot = "evening"
    elif 21 <= hour < 24:
        slot = "night"
    else:
        slot = "midnight"

    return random.choice(time_lines[slot])


def get_weather_emoji(condition_id, cloudiness, local_hour):
    is_night = (local_hour >= 20 or local_hour < 5)

    if is_night:
        if 200 <= condition_id < 600:
            return "⛈️"
        if condition_id == 800:
            return "🌙"
        return "☁️"

    if 200 <= condition_id < 300:
        return "⛈️"
    if 300 <= condition_id < 600:
        return "🌧️"
    if 600 <= condition_id < 700:
        return "❄️"
    if 700 <= condition_id < 800:
        return "🌫️"
    if condition_id == 800:
        return "☀️" if cloudiness < 20 else "🌤️"
    if 801 <= condition_id < 900:
        if cloudiness < 40:
            return "🌤️"
        if cloudiness < 80:
            return "⛅"
        return "☁️"
    return "🌍"


def fetch_weather_data():
    nepal_tz = timezone(timedelta(hours=5, minutes=45))
    local_now = datetime.now(nepal_tz)
    local_hour = local_now.hour

    context = check_nepali_context(local_now)

    if not OPENWEATHER_API_KEY:
        sys.exit("❌ OPENWEATHER_API_KEY is not set; refusing to write a partial status.")

    url = "https://api.openweathermap.org/data/2.5/weather"
    params = {"q": LOCATION, "appid": OPENWEATHER_API_KEY, "units": "metric"}
    try:
        response = requests.get(url, params=params, timeout=15)
        response.raise_for_status()
        data = response.json()
        weather = data["weather"][0]
        main = data["main"]
        condition_id = weather["id"]
        temp = main["temp"]
        description = weather["description"]
    except (requests.RequestException, ValueError, KeyError, IndexError, TypeError) as e:
        # Don't leak the API key: requests errors include the full URL.
        msg = str(e).replace(OPENWEATHER_API_KEY, "***")
        sys.exit(f"❌ Weather API error: {msg}")

    cloudiness = data.get("clouds", {}).get("all", 0)
    status_msg = get_status_message(local_hour, context)
    weather_icon = get_weather_emoji(condition_id, cloudiness, local_hour)

    status_text = (
        f"{status_msg} · "
        f"{weather_icon} {description.title()} · "
        f"🌡️ {temp}°C · "
        f"📅 BS: {context['bs_date']}"
    )
    print(f"Nepal time: {local_now.isoformat()}")
    return {"status_text": status_text}


def update_readme(data):
    with open(README_FILE, "r", encoding="utf-8") as f:
        content = f.read()

    start_marker = "<!-- WEATHER_START -->"
    end_marker = "<!-- WEATHER_END -->"

    new_block = (
        f"{start_marker}\n<div align=\"center\">\n\n"
        f"**Current Status:** {data['status_text']}\n\n"
        f"</div>\n{end_marker}"
    )

    pattern = re.compile(f"{re.escape(start_marker)}.*?{re.escape(end_marker)}", re.DOTALL)

    if pattern.search(content):
        new_content = pattern.sub(new_block, content)
    else:
        sys.exit("❌ WEATHER_START/WEATHER_END markers not found in README.md")

    with open(README_FILE, "w", encoding="utf-8") as f:
        f.write(new_content)

    print(f"✅ README updated: {data['status_text']}")
    return True


if __name__ == "__main__":
    weather_data = fetch_weather_data()
    update_readme(weather_data)
