from drafter import *
from dataclasses import dataclass
from difflib import SequenceMatcher
import csv
import io
import random
import re

COLOR_BLUE = "#4255ff"
COLOR_PURPLE = "#8b5cf6"
COLOR_GREEN = "#23b26d"
COLOR_RED = "#ff6b6b"
COLOR_YELLOW = "#ffcd1f" 
COLOR_GRAY = "#8a90a6"
COLOR_DARK = "#282e3e"
COLOR_ORANGE = "#f97316"
COLOR_CYAN = "#06b6d4"
COLOR_PINK = "#ec4899"
COLOR_INDIGO = "#312e81"

SUBJECT_COLORS = {
    "Biology": COLOR_GREEN,
    "Chemistry": COLOR_RED,
    "Math": COLOR_BLUE,
    "History": "#e8890c",
    "English": "#d946ef",
}
DEFAULT_SUBJECT_COLOR = COLOR_PURPLE
CHOICE_COLORS = [COLOR_ORANGE, COLOR_CYAN, COLOR_PINK, COLOR_INDIGO]

GAME_INFO = {
    "Flashcards": ("🃏", COLOR_BLUE, "Flip the card, then rate yourself."),
    "Quiz Blitz": ("⚡", COLOR_ORANGE, "Pick the right answer from up to four choices."),
    "Type It": ("⌨️", COLOR_CYAN, "Type the answer from memory. Small typos are forgiven."),
    "True or False": ("🎯", COLOR_PINK, "Is the answer on the card the real one?"),
    "Survival": ("❤️", COLOR_RED, "Three hearts. Every miss costs one. How far can you go?"),
}
GAME_NAMES = list(GAME_INFO.keys())
GAME_LABELS = [f"{GAME_INFO[name][0]} {name}" for name in GAME_NAMES]
GAME_NAME_BY_LABEL = {f"{GAME_INFO[name][0]} {name}": name for name in GAME_NAMES}
GAMES_NEEDING_OPTIONS = ["Quiz Blitz", "True or False", "Survival"]

ROUND_LENGTHS = {"Quick (5 cards)": 5, "Medium (10 cards)": 10, "Full deck": 0}

MAX_HEARTS = 3
XP_PER_CORRECT = 10
XP_STREAK_BONUS = 2
XP_PER_LEVEL = 100
MASTERY_TARGET = 3

set_website_title("Study Site")
add_website_css("body", "background: linear-gradient(135deg, #4255ff 0%, #8b5cf6 100%); "
                        "font-family: 'Segoe UI', sans-serif; color: #ffffff; min-height: 100vh;")
add_website_css("h1, h2, h3", "color: white; text-shadow: 0 2px 4px rgba(0,0,0,0.2);")
add_website_css("button", "background: #ffcd1f; color: #282e3e; border: none; border-radius: 12px; "
                          "padding: 10px 20px; font-weight: 700; font-size: 1rem; cursor: pointer; "
                          "margin: 4px; transition: transform 0.1s;")
add_website_css("button:hover", "transform: translateY(-2px); background: #ffdb5c; box-shadow: 0 6px 0 rgba(0,0,0,0.2);")
add_website_css("button:active", "transform: translateY(2px); box-shadow: 0 1px 0 rgba(0,0,0,0.2);")
add_website_css("input, select", "border-radius: 8px; border: 2px solid #d9dde8; padding: 8px; margin: 4px;"
                                 "font-size: 1.05rem; color: #282e3e; background: white;")


@dataclass
class Flashcard:
    question: str
    answer: str
    subject: str
    topic: str
    correct_count: int
    incorrect_count: int
    needs_review: bool


@dataclass
class StudySession:
    subject: str
    mode: str
    correct_answers: int
    incorrect_answers: int
    game: str
    xp_earned: int


@dataclass
class State:
    flashcards: list[Flashcard]
    completed_sessions: list[StudySession]
    study_deck_indexes: list[int]
    current_card_position: int
    answer_is_visible: bool
    session_correct_count: int
    session_incorrect_count: int
    selected_subject: str
    selected_mode: str
    status_message: str
    selected_game: str
    selected_length: str
    xp: int
    session_xp: int
    current_streak: int
    best_streak: int
    hearts: int
    question_answered: bool
    feedback_text: str
    feedback_is_good: bool
    quiz_choices: list[str]
    true_false_shown_answer: str
    true_false_is_real: bool


SAMPLE_CARDS = [
    ("What is the powerhouse of the cell?", "Mitochondrion", "Biology", "Cell Biology"),
    ("What is the basic unit of life?", "The cell", "Biology", "Cell Biology"),
    ("What is H2O?", "Water", "Chemistry", "Basics"),
    ("What is 7 x 8?", "56", "Math", "Multiplication"),
]


def create_flashcard(question_text: str, answer_text: str,
                     subject_name: str, topic_name: str) -> Flashcard:
    return Flashcard(question_text.strip(), answer_text.strip(),
                     subject_name.strip() or "General",
                     topic_name.strip() or "General",
                     0, 0, False)


def list_subjects(state: State) -> list[str]:
    subject_names = []
    for flashcard in state.flashcards:
        if flashcard.subject not in subject_names:
            subject_names.append(flashcard.subject)
    return subject_names


def get_subject_color(subject_name: str) -> str:
    return SUBJECT_COLORS.get(subject_name, DEFAULT_SUBJECT_COLOR)

def is_mastered(flashcard: Flashcard) -> bool:
    return flashcard.correct_count >= MASTERY_TARGET and not flashcard.needs_review

def get_mastery_color(flashcard: Flashcard) -> str:
    if flashcard.needs_review:
        return COLOR_RED
    if flashcard.correct_count > 0:
        return COLOR_GREEN
    if flashcard.correct_count > 0:
        return COLOR_YELLOW
    return COLOR_GRAY

def get_mastery_emoji(flashcard: Flashcard) -> str:
    if flashcard.needs_review:
        return "🔁"
    if is_mastered(flashcard):
        return "🏆"
    if flashcard.correct_count > 0:
        return "📈"
    return "🆕"

def calculate_percent(correct_total: int, answered_total: int) -> int:
    if answered_total == 0:
        return 0
    return round(100 * correct_total / answered_total)

def get_score_color(score_percent: int) -> str:
    if score_percent >= 80:
        return COLOR_GREEN
    if score_percent >= 50:
        return COLOR_YELLOW
    return COLOR_RED

def get_level(xp_total: int) -> int:
    return xp_total // XP_PER_LEVEL + 1


def get_current_card(state: State) -> Flashcard:
    return state.flashcards[state.study_deck_indexes[state.current_card_position]]


def session_is_active(state: State) -> bool:
    return (len(state.study_deck_indexes) > 0
            and 0 <= state.current_card_position < len(state.study_deck_indexes))


def count_distinct_answers(state: State) -> int:
    return len({flashcard.answer.strip().lower() for flashcard in state.flashcards})

def pick_wrong_answers(state: State, right_answer: str, how_many: int) -> list[str]:
    seen = {right_answer.strip().lower()}
    wrong_pool = []
    for flashcard in state.flashcards:
        key = flashcard.answer.strip().lower()
        if key not in seen:
            seen.add(key)
            wrong_pool.append(flashcard.answer)
    random.shuffle(wrong_pool)
    return wrong_pool[:how_many]


def simplify_text(text: str) -> str:
    words = re.sub(r"[^a-z0-9 ]", "", text.lower()).split()
    if len(words) > 1 and words[0] in ("the", "a", "an"):
        words = words[1:]
    return " ".join(words)

def judge_typed_answer(typed_text: str, right_answer: str) -> str:
    """Returns 'exact', 'close', or 'wrong'."""
    typed_simple = simplify_text(typed_text)
    right_simple = simplify_text(right_answer)
    if not typed_simple:
        return "wrong"
    if typed_simple == right_simple:
        return "exact"
    if len(right_simple) >= 6:
        if SequenceMatcher(None, typed_simple, right_simple).ratio() >= 0.85:
            return "close"
    return "wrong"


def build_hint_text(answer: str) -> str:
    return f"Hint: {len(answer)} characters, starts with \"{answer[0]}\""

def build_hearts_text(hearts: int) -> str:
    return "❤️" * hearts + "🖤" * (MAX_HEARTS - hearts)

def record_answer(state: State, flashcard: Flashcard, was_correct: bool) -> int:
    """Updates the card, the session, the streak, hearts and XP. Returns XP gained."""
    if was_correct:
        flashcard.correct_count += 1
        flashcard.needs_review = False
        state.session_correct_count += 1
        state.current_streak += 1
        state.best_streak = max(state.best_streak, state.current_streak)
        xp_gained = XP_PER_CORRECT + XP_STREAK_BONUS * min(state.current_streak - 1, 5)
        state.xp += xp_gained
        state.session_xp += xp_gained
        return xp_gained

    flashcard.incorrect_count += 1
    flashcard.needs_review = True
    state.session_incorrect_count += 1
    state.current_streak = 0
    if state.selected_game == "Survival":
        state.hearts = max(0, state.hearts - 1)
    return 0

def finish_answer(state: State, flashcard: Flashcard, was_correct: bool, extra_note: str = ""):
    old_level = get_level(state.xp)
    xp_gained = record_answer(state, flashcard, was_correct)
    state.question_answered = True
    state.feedback_is_good = was_correct

    if was_correct:
        feedback = f"✅ Correct! +{xp_gained} XP"
        if state.current_streak >= 3:
            feedback += f"   🔥 {state.current_streak} in a row!"
        if extra_note:
            feedback += f"   {extra_note}"
    else:
        feedback = f"❌ Not quite. The answer is: {flashcard.answer}"
        if extra_note:
            feedback += f"   {extra_note}"
        if state.selected_game == "Survival":
            feedback += f"   You have {build_hearts_text(state.hearts)} left."

    if get_level(state.xp) > old_level:
        feedback += f"    LEVEL UP! You are now level {get_level(state.xp)}!"
    state.feedback_text = feedback

def build_pill(display_text: str, background_color: str, text_color: str = "white") -> Div:
    return Div(
        display_text,
        style_display="inline-block",
        style_background_color=background_color,
        style_color=text_color,
        style_padding="6px 14px",
        style_border_radius="999px",
        style_font_weight="700",
        style_margin="4px",
    )


def build_stats_bar(state: State) -> Div:
    return Div(
        build_pill(f" Level {get_level(state.xp)}", COLOR_YELLOW, COLOR_DARK),
        build_pill(f" {state.xp} XP", COLOR_PINK),
        build_pill(f"Best streak {state.best_streak}", COLOR_ORANGE),
        style_text_align="center",
    )

def build_navigation_bar(state:State) -> list:
    return [Button("Home", index),
            Button("Materials", materials_page),
            Button("Study", study_plan_page),
            Button("Progress", progress_page),
            build_stats_bar(state),
            HorizontalRule()]


def build_card_face(display_text: str, background_color: str) -> Div:
    return Div(
        Header(display_text, 2),
        style_background_color=background_color,
        style_color="white",
        style_padding="60px 30px",
        style_border_radius="20px",
        style_text_align="center",
        style_box_shadow="0 8px 24px rgba(0,0,0,0.25)",
        style_margin="20px auto",
        style_max_width="600px",
    )


def build_progress_bar(finished_count: int, total_count: int, bar_color: str = COLOR_YELLOW) -> Div:
    percent_done = calculate_percent(finished_count, total_count)
    return Div(
        Div(style_width=f"{percent_done}%",
            style_height="14px",
            style_background_color=bar_color,
            style_border_radius="8px"),
        style_background_color="rgba(255,255,255,0.3)",
        style_border_radius="8px",
        style_max_width="600px",
        style_margin="10px auto",
    )

def build_stat_tile(big_text: str, label_text: str, tile_color: str) -> Div:
    return Div(
        Header(big_text, 1),
        label_text,
        style_background_color=tile_color,
        style_color="white",
        style_padding="16px 24px",
        style_border_radius="16px",
        style_text_align="center",
        style_box_shadow="0 6px 16px rgba(0,0,0,0.25)",
        style_min_width="150px",
    )

def build_mastery_row(flashcard: Flashcard) -> Div:
    return Div(
        f"{flashcard.question}  -  {flashcard.answer}",
        style_background_color="white",
        style_color=COLOR_DARK,
        style_border_left=f"8px solid {get_mastery_color(flashcard)}",
        style_border_radius="8px",
        style_padding="10px 14px",
        style_margin="6px auto",
        style_max_width="600px",
    )

def build_badge(badge_name: str, description: str, is_earned: bool) -> Div:
    if is_earned:
        return Div(f"{badge_name}", Div(description, style_font_size="0.75rem"),
                   style_display="inline-block",
                   style_background_color=COLOR_YELLOW,
                   style_color=COLOR_DARK,
                   style_padding="8px 14px",
                   style_border_radius="14px",
                   style_font_weight="700",
                   style_margin="5px",
                   style_text_align="center")
    return Div(f"🔒 {badge_name}", Div(description, style_font_size="0.75rem"),
               style_display="inline-block",
               style_background_color="rgba(255,255,255,0.18)",
               style_color="rgba(255,255,255,0.75)",
               style_padding="8px 14px",
               style_border_radius="14px",
               style_margin="5px",
               style_text_align="center")

def list_badges(state: State) -> list[tuple[str, str, bool]]:
    mastered_total = len([card for card in state.flashcards if is_mastered(card)])
    perfect_round = any(
        session.incorrect_answers == 0 and session.correct_answers >= 3
        for session in state.completed_sessions)
    games_played = {session.game for session in state.completed_sessions}
    return [
        ("First Steps", "Finish a session", len(state.completed_sessions) >= 1),
        ("Card Collector", "Have 10 cards", len(state.flashcards) >= 10),
        ("On Fire", "Get a 5 streak", state.best_streak >= 5),
        ("Perfect Round", "3+ cards, no misses", perfect_round),
        ("Brainiac", "Master 5 cards", mastered_total >= 5),
        ("Game Hopper", "Play 3 different games", len(games_played) >= 3),
        ("Rising Star", "Reach level 5", get_level(state.xp) >= 5),
    ]

def build_badge_row(state: State) -> Div:
    return Div(
        *[build_badge(name, description, earned)
          for name, description, earned in list_badges(state)],
        style_text_align="center",
        style_max_width="700px",
        style_margin="10px auto",
    )

def parse_csv_text(csv_text: str) -> list[Flashcard]:
    all_rows = list(csv.reader(io.StringIO(csv_text)))
    imported_cards = []
    if not all_rows:
        return imported_cards

    header_names = [name.strip().lower() for name in all_rows[0]]
    if "question" in header_names and "answer" in header_names:
        question_column = header_names.index("question")
        answer_column = header_names.index("answer")
        subject_column = header_names.index("subject") if "subject" in header_names else -1
        topic_column = header_names.index("topic") if "topic" in header_names else -1
        all_rows = all_rows[1:]
    else:
        question_column, answer_column, subject_column, topic_column = 0, 1, 2, 3

    def read_cell(row: list, column_number: int) -> str:
        if 0 <= column_number < len(row):
            return row[column_number]
        return ""

    for row in all_rows:
        question_text = read_cell(row, question_column)
        answer_text = read_cell(row, answer_column)
        if question_text.strip() and answer_text.strip():
            imported_cards.append(create_flashcard(
                question_text, answer_text,
                read_cell(row, subject_column), read_cell(row, topic_column)))
    return imported_cards


@route
def index(state: State) -> Page:
    review_count = len([card for card in state.flashcards if card.needs_review])
    mastered_count = len([card for card in state.flashcards if is_mastered(card)])
    xp_into_level = state.xp % XP_PER_LEVEL
    return Page(state, [
        Div(Header("Study Site", 1),
            "Import your own flashcards and turn them into study games.",
            style_text_align="center", style_margin="30px auto"),
        build_stats_bar(state),
        Div(f"{xp_into_level} / {XP_PER_LEVEL} XP to level {get_level(state.xp) + 1}",
            style_text_align="center"),
        build_progress_bar(xp_into_level, XP_PER_LEVEL, COLOR_YELLOW),
        Div(build_stat_tile(str(len(state.flashcards)), "cards loaded", COLOR_BLUE),
            build_stat_tile(str(review_count), "need review 🔁", COLOR_RED),
            build_stat_tile(str(mastered_count), "mastered 🏆", COLOR_GREEN),
            build_stat_tile(str(len(state.completed_sessions)), "sessions done", COLOR_PURPLE),
            style_display="flex", style_flex_wrap="wrap", style_justify_content="center",
            style_gap="14px", style_margin="20px auto"),
        Div(Button("📚 My Materials", materials_page),
            Button("🎮 Start Playing", study_plan_page),
            Button("📊 Progress", progress_page),
            style_text_align="center"),
    ])


@route
def materials_page(state: State) -> Page:
    page_content = build_navigation_bar(state) + [Header("My Materials", 2)]
    if state.status_message:
        page_content += [state.status_message, HorizontalRule()]
        state.status_message = ""

    page_content += [
        Header("Import a CSV", 3),
        "Columns: question, answer, subject, topic (subject and topic are optional).",
        LineBreak(),
        FileUpload("csv_file"),
        Button("Import CSV", import_csv_file),
        HorizontalRule(),
        Header("Add a card by hand", 3),
        "Question:", TextBox("question_text", ""), LineBreak(),
        "Answer:", TextBox("answer_text", ""), LineBreak(),
        "Subject:", TextBox("subject_name", ""), LineBreak(),
        "Topic:", TextBox("topic_name", ""), LineBreak(),
        Button("Add Card", add_manual_card),
        Button("Load Sample Cards", load_sample_cards),
        Button("Clear All Cards", clear_all_cards),
        HorizontalRule(),
        Header(f"Preview ({len(state.flashcards)} cards)", 3),
        " new (gray)    needs review (red)    learning (yellow)    mastered (green)",
    ]
    for flashcard in state.flashcards:
        page_content.append(build_mastery_row(flashcard))
    return Page(state, page_content)


@route
def import_csv_file(state: State, csv_file: bytes) -> Page:
    try:
        if isinstance(csv_file, bytes):
            csv_text = csv_file.decode("utf-8-sig")
        else:
            csv_text = str(csv_file)
        imported_cards = parse_csv_text(csv_text)
    except Exception:
        state.status_message = "Sorry, that file could not be read. Is it a UTF-8 CSV?"
        return materials_page(state)
    state.flashcards.extend(imported_cards)
    state.status_message = f"Imported {len(imported_cards)} cards."
    return materials_page(state)


@route
def add_manual_card(state: State, question_text: str, answer_text: str,
                    subject_name: str, topic_name: str) -> Page:
    if question_text.strip() and answer_text.strip():
        state.flashcards.append(
            create_flashcard(question_text, answer_text, subject_name, topic_name))
        state.status_message = "Card added."
    else:
        state.status_message = "Please fill in both a question and an answer."
    return materials_page(state)


@route
def load_sample_cards(state: State) -> Page:
    for question_text, answer_text, subject_name, topic_name in SAMPLE_CARDS:
        state.flashcards.append(
            create_flashcard(question_text, answer_text, subject_name, topic_name))
    state.status_message = "Sample cards loaded."
    return materials_page(state)


@route
def clear_all_cards(state: State) -> Page:
    state.flashcards = []
    state.status_message = "All cards cleared."
    return materials_page(state)


@route
def study_plan_page(state: State) -> Page:
    page_content = build_navigation_bar(state) + [Header("Game Arcade", 2)]
    if not state.flashcards:
        page_content += ["You need some flashcards first.",
                         Button("Go to Materials", materials_page)]
        return Page(state, page_content)
    if state.status_message:
        page_content += [state.status_message, HorizontalRule()]
        state.status_message = ""
    default_game_label = f"{GAME_INFO[state.selected_game][0]} {state.selected_game}"
    page_content += [
        "Game:",
        SelectBox("game_choice", GAME_LABELS, default_game_label),
        LineBreak(),
        "Subject:",
        SelectBox("subject_choice", ["All"] + list_subjects(state), "All"),
        LineBreak(),
        "Which cards?",
        SelectBox("mode_choice", ["All cards", "Missed cards only"], "All cards"),
        LineBreak(),
        "How long?",
        SelectBox("length_choice", list(ROUND_LENGTHS.keys()), "Quick (5 cards)"),
        LineBreak(),
        Button("Let's go!", start_study_session),
    ]
    return Page(state, page_content)


@route
def start_study_session(state: State, subject_choice: str, mode_choice: str, length_choice: str, game_choice: str) -> Page:
    game_name = GAME_NAME_BY_LABEL.get(game_choice, "Flashcards")
    return begin_session(state, subject_choice, mode_choice, length_choice, game_name)


def begin_session(state: State, subject_choice: str, mode_choice: str,
                  length_choice: str, game_name: str) -> Page:
    chosen_indexes = []

    for card_index, flashcard in enumerate(state.flashcards):
        if subject_choice != "All" and flashcard.subject != subject_choice:
            continue
        if mode_choice == "Missed cards only" and not flashcard.needs_review:
            continue
        chosen_indexes.append(card_index)

    if not chosen_indexes:
        if mode_choice == "Missed cards only":
            state.status_message = "No missed cards here. Nice work! 🎉"
        else:
            state.status_message = "No cards match those choices."
        return study_plan_page(state)

    if game_name in GAMES_NEEDING_OPTIONS and count_distinct_answers(state) < 2:
        state.status_message = (f"{game_name} needs at least 2 different answers among your "
                                "cards. Add more cards or try Flashcards or Type It.")
        return study_plan_page(state)

    random.shuffle(chosen_indexes)
    round_limit = ROUND_LENGTHS.get(length_choice, 0)
    if round_limit > 0:
        chosen_indexes = chosen_indexes[:round_limit]

                  
    state.study_deck_indexes = chosen_indexes
    state.current_card_position = 0
    state.session_correct_count = 0
    state.session_incorrect_count = 0
    state.session_xp = 0
    state.current_streak = 0
    state.hearts = MAX_HEARTS
    state.selected_subject = subject_choice
    state.selected_mode = mode_choice
    state.selected_length = length_choice
    state.selected_game = game_name
    state.status_message = ""
    prepare_question(state)
    return show_current_question(state)

def prepare_question(state: State):
    """Resets per-question state and sets up whatever the current game needs."""
    state.question_answered = False
    state.answer_is_visible = False
    state.feedback_text = ""
    state.feedback_is_good = False
    flashcard = get_current_card(state)

    if state.selected_game in ("Quiz Blitz", "Survival"):
        choices = [flashcard.answer] + pick_wrong_answers(state, flashcard.answer, 3)
        random.shuffle(choices)
        state.quiz_choices = choices
    elif state.selected_game == "True or False":
        wrong_answers = pick_wrong_answers(state, flashcard.answer, 1)
        state.true_false_is_real = random.random() < 0.5 or not wrong_answers
        if state.true_false_is_real:
            state.true_false_shown_answer = flashcard.answer
        else:
            state.true_false_shown_answer = wrong_answers[0]

def show_current_question(state: State) -> Page:
    if not session_is_active(state):
        return study_plan_page(state)
    if state.selected_game in ("Quiz Blitz", "Survival"):
        return quiz_page(state)
    if state.selected_game == "Type It":
        return typing_page(state)
    if state.selected_game == "True or False":
        return true_false_page(state)
    return flashcard_game_page(state)


@route
def next_question(state: State) -> Page:
    state.current_card_position += 1
    out_of_hearts = state.selected_game == "Survival" and state.hearts <= 0
    if out_of_hearts or state.current_card_position >= len(state.study_deck_indexes):
        return results_page(state)
    prepare_question(state)
    return show_current_question(state)

def build_game_header(state: State, flashcard: Flashcard,
                      include_question: bool = True) -> list:
    emoji, game_color, _ = GAME_INFO[state.selected_game]
    deck_size = len(state.study_deck_indexes)
    cards_finished = state.current_card_position

    status_bits = [f"Card {cards_finished + 1} of {deck_size}",
                   f"✅ {state.session_correct_count}",
                   f"❌ {state.session_incorrect_count}"]
    if state.current_streak >= 2:
        status_bits.append(f"🔥 {state.current_streak}")
    if state.selected_game == "Survival":
        status_bits.insert(0, build_hearts_text(state.hearts))

    header_content = [
        Div(build_pill(f"{emoji} {state.selected_game}", game_color),
            build_pill(f"{flashcard.subject} - {flashcard.topic}",
                       get_subject_color(flashcard.subject)),
            style_text_align="center", style_margin="12px"),
        build_progress_bar(cards_finished, deck_size, game_color),
        Div("     ".join(status_bits), style_text_align="center"),
    ]
    if include_question:
        header_content.append(
            build_card_face(flashcard.question, get_subject_color(flashcard.subject)))
    return header_content

def build_feedback_panel(state: State) -> Div:
    is_last_card = state.current_card_position + 1 >= len(state.study_deck_indexes)
    out_of_hearts = state.selected_game == "Survival" and state.hearts <= 0
    next_label = "See results 🏁" if (is_last_card or out_of_hearts) else "Next ➜"
    return Div(
        Div(state.feedback_text, style_font_size="1.2rem", style_margin_bottom="10px"),
        Button(next_label, next_question),
        style_background_color=COLOR_GREEN if state.feedback_is_good else COLOR_RED,
        style_color="white",
        style_padding="20px",
        style_border_radius="16px",
        style_text_align="center",
        style_box_shadow="0 8px 24px rgba(0,0,0,0.25)",
        style_max_width="600px",
        style_margin="10px auto",
    )

def build_flip_card(display_text: str, background_color: str, side_label: str) -> Div:
    return Div(
        Div(side_label, style_font_weight="700", style_letter_spacing="2px",
            style_margin_bottom="6px"),
        Button(display_text, flip_card,
               style_background_color=background_color,
               style_color="white",
               style_width="100%",
               style_padding="60px 30px",
               style_font_size="1.8rem",
               style_border_radius="20px",
               style_box_shadow="0 8px 24px rgba(0,0,0,0.25)"),
        Div("Click the card to flip it", style_font_size="0.9rem"),
        style_text_align="center",
        style_max_width="600px",
        style_margin="20px auto",
    )

@route
def flashcard_game_page(state: State) -> Page:
    if not session_is_active(state):
        return study_plan_page(state)
    current_card = get_current_card(state)
    page_content = build_game_header(state, current_card, include_question=False)

    if state.answer_is_visible:
        page_content += [
            build_flip_card(current_card.answer, COLOR_GREEN, "ANSWER"),
            Div("Did you know it?",
                Button("I knew it 😎", mark_card_known,
                       style_background_color=COLOR_GREEN, style_color="white"),
                Button("I missed it 😅", mark_card_missed,
                       style_background_color=COLOR_RED, style_color="white"),
                style_text_align="center"),
        ]
    else:
        page_content.append(build_flip_card(
            current_card.question, get_subject_color(current_card.subject), "QUESTION"))

    page_content.append(
        Div(Button("Quit Session", results_page), style_text_align="center"))
    return Page(state, page_content)

@route
def flip_card(state: State) -> Page:
    if not session_is_active(state):
        return study_plan_page(state)
    state.answer_is_visible = not state.answer_is_visible
    return flashcard_game_page(state)


@route
def mark_card_known(state: State) -> Page:
    if not session_is_active(state):
        return study_plan_page(state)
    record_answer(state, get_current_card(state), True)
    return next_question(state)


@route
def mark_card_missed(state: State) -> Page:
    if not session_is_active(state):
        return study_plan_page(state)
    record_answer(state, get_current_card(state), False)
    return next_question(state)

@route
def quiz_page(state: State) -> Page:
    if not session_is_active(state):
        return study_plan_page(state)
    current_card = get_current_card(state)
    page_content = build_game_header(state, current_card)

    if state.question_answered:
        page_content.append(build_feedback_panel(state))
    else:
        for position, choice_text in enumerate(state.quiz_choices):
            page_content.append(Div(
                Button(f"{'ABCD'[position]}   {choice_text}",
                       get_choice_route(position),
                       style_background_color=CHOICE_COLORS[position],
                       style_color="white",
                       style_width="100%",
                       style_padding="16px",
                       style_font_size="1.2rem",
                       style_border="3px solid rgba(255,255,255,0.6)"),
                style_max_width="600px", style_margin="6px auto"))
        page_content.append(
            Div(Button("Quit Session", results_page), style_text_align="center"))
    return Page(state, page_content)

def handle_choice(state: State, position: int) -> Page:
    if not session_is_active(state):
        return study_plan_page(state)
    if state.question_answered or position >= len(state.quiz_choices):
        return quiz_page(state)
    current_card = get_current_card(state)
    was_correct = state.quiz_choices[position] == current_card.answer
    finish_answer(state, current_card, was_correct)
    return quiz_page(state)


@route
def pick_choice_a(state: State) -> Page:
    return handle_choice(state, 0)


@route
def pick_choice_b(state: State) -> Page:
    return handle_choice(state, 1)


@route
def pick_choice_c(state: State) -> Page:
    return handle_choice(state, 2)


@route
def pick_choice_d(state: State) -> Page:
    return handle_choice(state, 3)

def get_choice_route(position: int):
    return [pick_choice_a, pick_choice_b, pick_choice_c, pick_choice_d][position]

@route
def typing_page(state: State) -> Page:
    if not session_is_active(state):
        return study_plan_page(state)
    current_card = get_current_card(state)
    page_content = build_game_header(state, current_card)

    if state.question_answered:
        page_content.append(build_feedback_panel(state))
    else:
        page_content += [
            Div(build_hint_text(current_card.answer),
                style_text_align="center", style_margin="6px"),
            Div(TextBox("typed_answer", ""),
                Button("Check ✔", check_typed_answer),
                style_text_align="center"),
            Div(Button("Quit Session", results_page), style_text_align="center"),
        ]
    return Page(state, page_content)

@route
def check_typed_answer(state: State, typed_answer: str) -> Page:
    if not session_is_active(state):
        return study_plan_page(state)
    if state.question_answered:
        return typing_page(state)
    current_card = get_current_card(state)
    verdict = judge_typed_answer(typed_answer, current_card.answer)
    if verdict == "exact":
        finish_answer(state, current_card, True)
    elif verdict == "close":
        finish_answer(state, current_card, True,
                      f"(Close enough! Exact answer: {current_card.answer})")
    else:
        finish_answer(state, current_card, False,
                      f"You typed: \"{typed_answer.strip()}\"" if typed_answer.strip() else "")
    return typing_page(state)

@route
def true_false_page(state: State) -> Page:
    if not session_is_active(state):
        return study_plan_page(state)
    current_card = get_current_card(state)
    page_content = build_game_header(state, current_card)
    page_content.append(Div("Someone says the answer is...", style_text_align="center"))
    page_content.append(build_card_face(state.true_false_shown_answer, COLOR_INDIGO))

    if state.question_answered:
        page_content.append(build_feedback_panel(state))
    else:
        page_content += [
            Div(Button("✅ True", answer_true,
                       style_background_color=COLOR_GREEN, style_color="white",
                       style_padding="16px 36px", style_font_size="1.3rem"),
                Button("❌ False", answer_false,
                       style_background_color=COLOR_RED, style_color="white",
                       style_padding="16px 36px", style_font_size="1.3rem"),
                style_text_align="center"),
            Div(Button("Quit Session", results_page), style_text_align="center"),
        ]
    return Page(state, page_content)

def handle_true_false(state: State, said_true: bool) -> Page:
    if not session_is_active(state):
        return study_plan_page(state)
    if state.question_answered:
        return true_false_page(state)
    current_card = get_current_card(state)
    was_correct = said_true == state.true_false_is_real
    note = ""
    if was_correct and not state.true_false_is_real:
        note = f"The real answer is {current_card.answer}."
    finish_answer(state, current_card, was_correct, note)
    return true_false_page(state)


@route
def answer_true(state: State) -> Page:
    return handle_true_false(state, True)


@route
def answer_false(state: State) -> Page:
    return handle_true_false(state, False)

@route
def results_page(state: State) -> Page:
    correct_total = state.session_correct_count
    incorrect_total = state.session_incorrect_count
    answered_total = correct_total + incorrect_total
    xp_earned = state.session_xp
    played_game = state.selected_game
    ran_out_of_hearts = played_game == "Survival" and state.hearts <= 0

    if answered_total > 0:
        state.completed_sessions.append(StudySession(
            state.selected_subject, state.selected_mode,
            correct_total, incorrect_total, played_game, xp_earned))
    score_percent = calculate_percent(correct_total, answered_total)

    if answered_total == 0:
        summary_text = "No cards answered this time."
    elif score_percent >= 80:
        summary_text = f"Amazing! You scored {score_percent}%."
    elif score_percent >= 50:
        summary_text = f"Nice work! You scored {score_percent}%."
    else:
        summary_text = f"Keep going! You scored {score_percent}%."

    state.study_deck_indexes = []
    state.current_card_position = 0
    state.answer_is_visible = False
    state.question_answered = False
    state.session_correct_count = 0
    state.session_incorrect_count = 0
    state.session_xp = 0

    return Page(state, [
        build_stats_bar(state),
        build_card_face(summary_text,
                        COLOR_GREEN if score_percent >= 50 and not ran_out_of_hearts else COLOR_PURPLE),
        Div(f"✅ Correct: {correct_total}     ❌ Missed: {incorrect_total}     "
            f"✨ +{xp_earned} XP",
            style_text_align="center", style_margin="10px"),
        Div(Button("Play Again", play_again),
            Button("Review Missed Cards", review_missed_cards),
            Button("Pick Another Game", study_plan_page),
            Button("Progress", progress_page),
            Button("Home", index),
            style_text_align="center"),
    ])

@route
def play_again(state: State) -> Page:
    return begin_session(state, state.selected_subject, state.selected_mode,
                         state.selected_length, state.selected_game)


@route
def review_missed_cards(state: State) -> Page:
    return begin_session(state, state.selected_subject, "Missed cards only",
                         "Full deck", state.selected_game)

@route
def progress_page(state: State) -> Page:
    page_content = build_navigation_bar(state) + [Header("Progress", 2),Header("Badges", 3),
        build_badge_row(state),]
    if state.flashcards:
        page_content.append(Header("Mastery by subject", 3))
        for subject_name in list_subjects(state):
            subject_cards = [card for card in state.flashcards if card.subject == subject_name]
            mastered_total = len([card for card in subject_cards if is_mastered(card)])
            page_content.append(Div(
                f"{subject_name}: {mastered_total}/{len(subject_cards)} mastered 🏆",
                style_text_align="center"))
            page_content.append(build_progress_bar(
                mastered_total, len(subject_cards), get_subject_color(subject_name)))

    page_content.append(Header("Sessions", 3))
    if not state.completed_sessions:
        page_content.append("No sessions yet. Finish a game to see results here.")
        return Page(state, page_content)

    for session_number, session in enumerate(state.completed_sessions, start=1):
        answered_total = session.correct_answers + session.incorrect_answers
        score_percent = calculate_percent(session.correct_answers, answered_total)
        game_emoji = GAME_INFO.get(session.game, ("🎮",))[0]
        page_content.append(Div(
            f"{game_emoji} Session {session_number}: {session.game} - {session.subject} "
            f"({session.mode}) - {score_percent}%  "
            f"[{session.correct_answers}/{answered_total}]  +{session.xp_earned} XP",
            style_text_align="center"))
        page_content.append(build_progress_bar(
            session.correct_answers, answered_total, get_score_color(score_percent)))
    return Page(state, page_content)


start_server(State(
    flashcards=[], completed_sessions=[], study_deck_indexes=[], current_card_position=0,
    answer_is_visible=False, session_correct_count=0, session_incorrect_count=0,
    selected_subject="All", selected_mode="All cards", status_message="",
    selected_game="Quiz Blitz", selected_length="Quick (5 cards)", xp=0, session_xp=0,
    current_streak=0, best_streak=0, hearts=MAX_HEARTS, question_answered=False,
    feedback_text="", feedback_is_good=False, quiz_choices=[],
    true_false_shown_answer="", true_false_is_real=True))
