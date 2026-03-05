from flask import Flask, request, jsonify
import requests
from bs4 import BeautifulSoup
import re

app = Flask(__name__)

def get_latest_chapter(source_url):
    try:
        response = requests.get(source_url)
        response.raise_for_status()

        soup = BeautifulSoup(response.content, 'html.parser')

        title_tag = soup.find('h3', class_='title')
        title = title_tag.text.strip() if title_tag else "Unknown Title"

        chapter_list = soup.find('ul', class_='l-chapters')
        if not chapter_list:
            return {"error": "Chapter list not found."}

        first_chapter_link = chapter_list.find('a')
        if not first_chapter_link or 'title' not in first_chapter_link.attrs:
            return {"error": "Chapter title not found."}

        chapter_title = first_chapter_link['title']
        match = re.search(r'Chapter\s+(\d+)', chapter_title, re.IGNORECASE)
        if not match:
            return {"error": "Chapter number not found in title."}

        return {
            "title": title,
            "total_chapters": int(match.group(1))
        }

    except Exception as e:
        return {"error": str(e)}

def notify_main_program(novel_title, online_chapters, server_url="http://localhost:5004/update_chapters"):
    payload = {
        "title": novel_title,
        "chapters": online_chapters
    }
    try:
        response = requests.post(server_url, json=payload)
        if response.status_code == 200:
            print(f"Successfully notified main program about '{novel_title}' update.")
        else:
            print(f"Failed to notify main program: {response.status_code} - {response.text}")
    except Exception as e:
        print(f"Error notifying main program: {e}")

@app.route('/check_updates', methods=['POST'])
def check_updates():
    data = request.json
    novels = data.get("novels", [])
    updates = []

    for novel in novels:
        if not novel.get("favorite") or "source_url" not in novel:
            continue

        result = get_latest_chapter(novel["source_url"])
        if "error" in result:
            continue

        online_chapters = result["total_chapters"]
        local_chapters = novel.get("total_chapters", 0)

        if online_chapters > local_chapters:
            updates.append({
                "title": novel["title"],
                "local_chapters": local_chapters,
                "online_chapters": online_chapters,
                "new_chapters": online_chapters - local_chapters
            })
            notify_main_program(novel["title"], online_chapters)

    return jsonify({"updates": updates}), 200

if __name__ == '__main__':
    app.run(port=5001)
