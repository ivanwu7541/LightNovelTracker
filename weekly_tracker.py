import json
from flask import Flask, request, jsonify
from datetime import datetime, timedelta
import os

app = Flask(__name__)
WEEKLY_FILE = "weekly_data.json"

def load_weekly_data():
    if os.path.exists(WEEKLY_FILE):
        with open(WEEKLY_FILE, 'r') as file:
            try:
                return json.load(file)
            except json.JSONDecodeError:
                return {}
    return {}

def save_weekly_data(data):
    with open(WEEKLY_FILE, 'w') as file:
        json.dump(data, file, indent=4)

def get_current_week_range():
    today = datetime.today()
    start = today - timedelta(days=today.weekday())  # Monday
    end = start + timedelta(days=6)  # Sunday
    return start.strftime("%m/%d/%Y") + " - " + end.strftime("%m/%d/%Y")

@app.route('/track', methods=['POST'])
def track_reading():
    data = request.json
    title = data.get("title")
    chapters = data.get("chapters_read", 0)

    if not title or not isinstance(chapters, int):
        return jsonify({"error": "Invalid data"}), 400

    week_key = get_current_week_range()
    weekly_data = load_weekly_data()

    if week_key not in weekly_data:
        weekly_data[week_key] = {}
    if title not in weekly_data[week_key]:
        weekly_data[week_key][title] = 0

    weekly_data[week_key][title] += chapters
    save_weekly_data(weekly_data)

    return jsonify({"message": "Tracked successfully."})

@app.route('/weekly_stats', methods=['GET'])
def get_weekly_stats():
    weekly_data = load_weekly_data()
    range_param = request.args.get("range", "all")

    sorted_weeks = sorted(
        weekly_data.items(),
        key=lambda x: datetime.strptime(x[0].split(" - ")[0], "%m/%d/%Y"),
        reverse=True
    )

    if range_param == "last":
        stats = dict(sorted_weeks[:1])
    elif range_param.isdigit():
        x = int(range_param)
        stats = dict(sorted_weeks[:x])
    else:
        stats = dict(sorted_weeks)

    return jsonify({"stats": stats})

if __name__ == '__main__':
    app.run(port=5002)