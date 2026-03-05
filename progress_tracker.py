from flask import Flask, request, jsonify

app = Flask(__name__)

@app.route('/progress', methods=['GET'])
def get_progress():
    try:
        current = int(request.args.get("current", 0))
        total = int(request.args.get("total", 0))
    except (TypeError, ValueError):
        return jsonify({"error": "Invalid chapter input"}), 400

    if total <= 0:
        return jsonify({
            "progress_text": "Progress: Total chapters not set.",
            "bar": "",
            "percent": None
        })

    percent = (current / total) * 100
    bar = int(percent // 5) * '#' + int((100 - percent) // 5) * '-'

    return jsonify({
        "progress_text": f"Progress: {current} / {total} chapters",
        "bar": bar,
        "percent": round(percent, 1)
    })

if __name__ == '__main__':
    app.run(debug=True, port=5003)