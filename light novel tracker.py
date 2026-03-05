from flask import Flask, request, jsonify
from threading import Thread
import json
import os
import requests


DATA_FILE = "novel_tracker.json"


def load_novels():
    if os.path.exists(DATA_FILE):
        with open(DATA_FILE, 'r') as file:
            try:
                return json.load(file)
            except json.JSONDecodeError:
                return []
    print("Novel tracker data not found: Creating new data file")
    return []

def save_novels(novels):
    with open(DATA_FILE, 'w') as file:
        json.dump(novels, file, indent=4)

def prompt_input(prompt):
    response = input(prompt).strip()
    return None if response == '`' else response

def update():
    print("\nWelcome to your novel tracker!")
    print("This tracker bookmarks your novels and keeps all your reading data locally.")

    novels = load_novels()
    
    # Calls microservice to check for updates on novels-----------------------------------------------------
    try:
        response = requests.post("http://localhost:5001/check_updates", json={"novels": novels})
        if response.status_code == 200:
            updates = response.json().get("updates", [])
            if not updates:
                print("\nAll favorited novels are up to date!")
            else:
                print("\nNew chapter updates found:")
                for novel in updates:
                    print(f"- {novel['title']}: {novel['new_chapters']} new chapter(s) "
                          f"(Local: {novel['local_chapters']} → Online: {novel['online_chapters']})")
        else:
            print("Failed to get updates from microservice:", response.status_code)
    except requests.RequestException as e:
        print("Connection to update checker failed:\n", e)
    #--------------------------------------------------------------------------------------------------------

    print("Enter the tilde key (`) to go back to the menu anytime.")

# Calls microservice to get progress bar data for novels
def progress_bar(novel):
    total = novel.get('total_chapters')
    current = novel.get('chapter')

    if not total or total <= 0:
        print("Progress: Total chapters not set.")
        return

    try:
        response = requests.get("http://localhost:5003/progress", params={
            "current": current,
            "total": total
        })
        if response.status_code == 200:
            data = response.json()
            print(f"{data['progress_text']}")
            print(f"[{data['bar']}] {data['percent']}%")
        else:
            print("[Error] Progress microservice failed:", response.text)
    except Exception as e:
        print("[Error] Could not connect to progress microservice:\n", e)

# Calls microservice to get weekly data displayed for user
def weekly_tracker(title, chapters_read):
    try:
        response = requests.post("http://localhost:5002/track", json={
            "title": title,
            "chapters_read": chapters_read
        })
        if response.status_code == 200:
            print("Weekly reading tracked.")
        else:
            print("Weekly tracker error:", response.text)
    except Exception as e:
        print("Could not connect to weekly tracker:", e)

def view_weekly_stats():
    print("\nWeekly Reading Stats")
    print("(1) View last week's reading")
    print("(2) View all recorded weeks")
    print("(3) View the last X weeks")
    choice = prompt_input("Enter your choice: ")
    if choice is None:
        return

    try:
        if choice == '1':
            response = requests.get("http://localhost:5002/weekly_stats", params={"range": "last"})
        elif choice == '2':
            response = requests.get("http://localhost:5002/weekly_stats", params={"range": "all"})
        elif choice == '3':
            x = prompt_input("Enter number of weeks to display: ")
            if x is None or not x.isdigit():
                print("Invalid input.")
                return
            response = requests.get("http://localhost:5002/weekly_stats", params={"range": x})
        else:
            print("Invalid selection.")
            return

        if response.status_code == 200:
            stats = response.json().get("stats", {})
            if not stats:
                print("No weekly data available.")
            else:
                for week, data in stats.items():
                    print(f"\n{week}:")
                    for title, count in data.items():
                        print(f"  - {title}: {count} chapters")
        else:
            print("Error getting weekly stats:", response.text)
    except Exception as e:
        print("Error connecting to weekly tracker:", e)

# Adds a novel using a URL, which then calls a microservice
def add_novel_url(novels):
    url = input("Enter the novel URL (e.g. https://novelfull.net/humanitys-great-sage.html): ").strip()

    if not url.startswith("http"):
        print("Invalid URL.")
        return

    if "/chapter-" in url:
        url = url.split("/chapter-")[0]
        print(f"Normalized to overview URL: {url}")

    novel_data = get_novel_data(url)

    if novel_data and "title" in novel_data:
        title = novel_data["title"]
        total_chapters = novel_data.get("total_chapters", 0)

        for novel in novels:
            if novel['title'].lower() == title.lower():
                print(f"This novel ('{title}') is already in your tracker.")
                return

        print(f"\nFetched novel info:")
        print(f"Title: {title}")
        print(f"Total Chapters Available: {total_chapters}")
        confirm = input("Would you like to add this novel to your tracker? (Y/N): ").strip().lower()
        if confirm != 'y':
            print("Cancelled adding novel.")
            return

        while True:
            current_chapter = prompt_input("What chapter are you currently at? ")
            if current_chapter is None:
                return
            if current_chapter.isdigit() and 0 <= int(current_chapter) <= total_chapters:
                break
            print("Invalid input. Please enter a valid chapter number.")

        favorite = prompt_input("Would you like to favorite this novel? (Y/N): ")
        if favorite is None:
            return

        novels.append({
            "title": title,
            "chapter": int(current_chapter),
            "total_chapters": total_chapters,
            "favorite": favorite.lower() == 'y',
            "source_url": url
        })
        save_novels(novels)
        print(f"'{title}' added to your tracker!")
    else:
        print("\nFailed to get novel data from microservice.")

# Microservice caller to add novel from URL
def get_novel_data(url):
    try:
        response = requests.get("http://localhost:5000/get_novel_data", params={"url": url})
        if response.status_code == 200:
            return response.json()
        else:
            print("Microservice error:", response.text)
            return None
    except requests.RequestException as e:
        print("Connection error:", e)
        return None

# Adds a novel using manual inputs from the user
def add_novel_manual(novels):
    print("\nAdding novel(s) to tracker")
    print("The following will be the information required to add a new novel.")
    print("The title")
    print("The current chapter")
    print("Yes or No to favorite it")

    while True:
        title = prompt_input("What is the title: ")
        if title is None: return

        similar_titles = [n for n in novels if title.lower() in n['title'].lower() or n['title'].lower() in title.lower()]
        if similar_titles:
            print("Warning: Similar title(s) found in tracker:")
            for n in similar_titles:
                print(f"- {n['title']}")
            confirm = input("Are you sure you want to add a new entry with this title? (Y/N): ").strip().lower()
            if confirm != 'y':
                print("\nCancelled adding novel.")
                continue

        while True:
            chapter = prompt_input("What chapter are you currently at: ")
            if chapter is None: return
            if not chapter.isdigit() or int(chapter) < 0:
                print("\nChapter must be a non-negative number.")
                continue
            break

        favorite = prompt_input("Would you like to favorite this novel? (Y/N): ")
        if favorite is None: return

        novels.append({
            "title": title,
            "chapter": int(chapter),
            "favorite": favorite.lower() == 'y'
        })
        save_novels(novels)
        print(f"'{title}' added successfully!")

        more = input("Add another novel? (Y/N): ").lower()
        if more != 'y':
            break

# Adds a novel to the tracker
def add_novel(novels):
    while True:
        print("\nHow would you like to add a novel?")
        print("(1) Manually")
        print("(2) By URL")
        option = prompt_input("Enter 1 or 2: ")
        if option is None:
            return
        if option == '1':
            add_novel_manual(novels)
            return
        elif option == '2':
            add_novel_url(novels)
            break
        else:
            print("\nInvalid choice. Please enter 1 or 2.")

# Update information of novel. User can use either buttons or titles, in case list gets too long
def update_novel(novels):
    if not novels:
        print("\nNo novels to update.")
        return

    while True:
        print("\nWhich novel would you like to update?")
        for i, novel in enumerate(novels):
            print(f"({i+1}). {novel['title']}")
        choice = prompt_input("Enter number or title: ")
        if choice is None:
            return

        selected = None
        if choice.isdigit():
            index = int(choice) - 1
            if 0 <= index < len(novels):
                selected = novels[index]
        else:
            for novel in novels:
                if novel['title'].lower() == choice.lower():
                    selected = novel
                    break

        if not selected:
            print("Novel not found. Try again.")
            continue

        while True:
            print(f"\nWhat would you like to update for '{selected['title']}'?")
            print("(1) Current chapter")
            print("(2) Source URL")
            print("(3) Total available chapters")
            print("(4) Completion status")
            print("(5) Favorite")
            print("(6) Delete")
            sub_choice = prompt_input("Your choice: ")
            if sub_choice is None:
                return

            if sub_choice == '1':
                new_chap = prompt_input("Enter new chapter number: ")
                if new_chap and new_chap.isdigit():
                    selected['chapter'] = int(new_chap)
                    save_novels(novels)
                    print("Chapter updated.")
            elif sub_choice == '2':
                new_url = prompt_input("Enter the new source URL: ")
                if new_url:
                    selected['source_url'] = new_url
                    save_novels(novels)
                    print("Source URL updated.")
            elif sub_choice == '3':
                new_total = prompt_input("Enter total chapters: ")
                if new_total and new_total.isdigit():
                    selected['total_chapters'] = int(new_total)
                    save_novels(novels)
                    print("Total chapters updated.")
            elif sub_choice == '4':
                status = prompt_input("Enter status (Currently Reading, Completed, Planned): ")
                if status:
                    selected['status'] = status
                    save_novels(novels)
                    print("Status updated.")
            elif sub_choice == '5':
                favorite = prompt_input("Favorite this novel? (Y/N): ")
                if favorite:
                    selected['favorite'] = favorite.lower() == 'y'
                    save_novels(novels)
                    print("Favorite status updated.")
            elif sub_choice == '6':
                confirm = prompt_input(f"Are you sure you want to delete '{selected['title']}'? (Y/N): ")
                if confirm and confirm.lower() == 'y':
                    novels.remove(selected)
                    save_novels(novels)
                    print("Novel deleted.")
            else:
                print("Invalid option. Try again.")
            break



# View novels from certain categories, or all novels
def view_novels(novels):
    if not novels:
        print("No novels tracked yet.")
        return

    while True:
        print("\nWhich category would you like to see the novels in?")
        print("(1) Favorited")
        print("(2) Currently Reading")
        print("(3) Completed")
        print("(4) Planned")
        print("(5) All Novels")
        
        choice = prompt_input("Enter category number: ")
        if choice is None: 
            return

        filtered = []
        for novel in novels:
            if choice == '1' and novel.get('favorite'):
                filtered.append(novel)
            elif choice == '2' and novel.get('status', '').lower() == 'currently reading':
                filtered.append(novel)
            elif choice == '3' and novel.get('status', '').lower() == 'completed':
                filtered.append(novel)
            elif choice == '4' and novel.get('status', '').lower() == 'planned':
                filtered.append(novel)
            elif choice == '5':
                filtered = novels
                break
        else:
            if choice not in {'1', '2', '3', '4', '5'}:
                print("\nInvalid category. Please try again.")
                continue

        print("\nNovels in selected category:")
        if not filtered:
            print("\nNo novels found in this category.")
        else:
            for novel in filtered:
                print(f"{novel['title']}: Chapter {novel['chapter']}")
                progress_bar(novel)
        break

# Starts the program
def main():
    novels = load_novels()
    update()

    while True:
        print("\nHome Page")
        print("----------------------------------------------------------")
        print("(1) Add a novel")
        print("(2) Update novel information")
        print("(3) View all current novels")
        print("(4) View weekly reading stats")
        print("(5) Exit")
        command = input("Enter your command: ").strip()

        if command == '1':
            add_novel(novels)
        elif command == '2':
            update_novel(novels)
        elif command == '3':
            view_novels(novels)
        elif command == '4':
            view_weekly_stats()
        elif command == '5' or command.lower() == 'exit':
            print("Goodbye!")
            break
        else:
            print("\nInvalid command. Enter a number between 1 and 4.")

def run_update_server():
    app = Flask(__name__)

    @app.route('/update_chapters', methods=['POST'])
    def update_chapters():
        data = request.get_json()
        title = data.get("title")
        new_chapters = data.get("chapters")

        novels = load_novels()
        for novel in novels:
            if novel['title'].lower() == title.lower():
                novel['total_chapters'] = new_chapters
                save_novels(novels)
                return jsonify({"status": "updated"}), 200

        return jsonify({"error": "title not found"}), 404

    app.run(port=5004)

Thread(target=run_update_server, daemon=True).start()

if __name__ == "__main__":
    main()
