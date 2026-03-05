from flask import Flask, request, jsonify
from bs4 import BeautifulSoup
import requests
import re
import urllib.robotparser

app = Flask(__name__)


@app.route('/get_novel_data', methods=['GET'])
def get_novel_data():
    url = request.args.get('url')
    if not url:
        return jsonify({"error": "Missing URL"}), 400

    if not is_scraping_allowed(url):
        return jsonify({"error": "Scraping not allowed by robots.txt"}), 403

    if not is_valid_url(url):
        return jsonify({"error": "Website potentially malicious."}), 400

    try:
        response = requests.get(url, timeout=10)
        response.raise_for_status()
    except requests.RequestException:
        return jsonify({"error": "Failed to fetch novel page. Your URL may be invalid."}), 500

    soup = BeautifulSoup(response.text, 'html.parser')

    try:
        # Get the novel title
        title_tag = soup.find('h3', class_='title')
        title = title_tag.text.strip() if title_tag else "Unknown Title"

        # Get the latest chapter from <ul class="l-chapters">
        chapter_list = soup.find('ul', class_='l-chapters')
        if not chapter_list:
            return jsonify({"error": "Couldn't find chapter list on the page."}), 500

        first_chapter_link = chapter_list.find('a')
        if not first_chapter_link or 'title' not in first_chapter_link.attrs:
            return jsonify({"error": "Couldn't find chapter title in the list."}), 500

        chapter_title = first_chapter_link['title']

        # Extract chapter number using regex
        match = re.search(r'Chapter\s+(\d+)', chapter_title, re.IGNORECASE)
        if not match:
            return jsonify({"error": "Couldn't extract chapter number from title."}), 500

        total_chapters = int(match.group(1))

    except Exception as e:
        return jsonify({"error": f"Failed to parse page: {str(e)}"}), 500

    return jsonify({
        "title": title,
        "total_chapters": total_chapters
    })


# Implementation of Robots.txt issue
def is_scraping_allowed(url, user_agent="*"):
    from urllib.parse import urlparse
    parsed_url = urlparse(url)
    robots_url = f"{parsed_url.scheme}://{parsed_url.netloc}/robots.txt"

    rp = urllib.robotparser.RobotFileParser()
    rp.set_url(robots_url)
    try:
        rp.read()
        return rp.can_fetch(user_agent, url)
    except:
        return False


# Security Checks - whitelisting
def is_valid_url(url):
    # Simple whitelist: only allow scraping from KNOWN domains as opposed to malicious sites
    return re.match(r'^https:\/\/(www\.)?novelfull\.net\/[a-zA-Z0-9\-]+\.html$', url) is not None

if __name__ == '__main__':
    app.run(debug=True, port=5000)