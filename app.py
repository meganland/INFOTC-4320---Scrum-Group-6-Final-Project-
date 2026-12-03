import os
import random
import string
from datetime import datetime, timezone
from flask import Flask, render_template, request
from flask_sqlalchemy import SQLAlchemy

app = Flask(__name__)

BASE_DIR = os.path.abspath(os.path.dirname(__file__))
app.config["SQLALCHEMY_DATABASE_URI"] = "sqlite:///" + os.path.join(BASE_DIR, "reservations.db")
app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False

db = SQLAlchemy(app)

COLUMN_MAP = {"A": 0, "B": 1, "C": 2, "D": 3}


# --- Models ---

class Reservation(db.Model):
    __tablename__ = "reservations"

    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    passengerName = db.Column(db.Text, nullable=False)
    seatRow = db.Column(db.Integer, nullable=False)
    seatColumn = db.Column(db.Integer, nullable=False)
    eTicketNumber = db.Column(db.Text, nullable=False)
    created = db.Column(db.DateTime, nullable=False, default=lambda: datetime.now(timezone.utc))


class Admin(db.Model):
    __tablename__ = "admins"

    username = db.Column(db.Text, primary_key=True)
    password = db.Column(db.Text, nullable=False)


# --- Database & Input Helpers ---

def parse_seat_value(val, letter_map=None):
    cleaned = str(val).strip().upper()
    if letter_map and cleaned in letter_map:
        return letter_map[cleaned]
    return int(cleaned)


def generate_ticket_code(length=8):
    while True:
        code = "".join(random.choices(string.ascii_uppercase + string.digits, k=length))
        if not Reservation.query.filter_by(eTicketNumber=code).first():
            return code


def get_all_reservations():
    return Reservation.query.order_by(Reservation.seatRow, Reservation.seatColumn).all()


def get_reservation_by_id(res_id):
    return Reservation.query.get(res_id)


def is_seat_taken(seat_row, seat_column):
    return (
        Reservation.query.filter_by(
            seatRow=parse_seat_value(seat_row),
            seatColumn=parse_seat_value(seat_column, COLUMN_MAP),
        ).first()
        is not None
    )


def create_reservation(first_name, last_name, seat_row, seat_column, reservation_code=None):
    row_int = parse_seat_value(seat_row)
    col_int = parse_seat_value(seat_column, COLUMN_MAP)
    full_name = f"{first_name.strip()} {last_name.strip()}".strip()
    code = reservation_code or generate_ticket_code()

    new_res = Reservation(
        passengerName=full_name,
        seatRow=row_int,
        seatColumn=col_int,
        eTicketNumber=code,
    )
    db.session.add(new_res)
    db.session.commit()
    return new_res


def load_initial_data(default_admin_user="admin", default_admin_pass="admin123", seed_reservations=None):
    db.create_all()

    if not Admin.query.filter_by(username=default_admin_user).first():
        db.session.add(Admin(username=default_admin_user, password=default_admin_pass))

    if seed_reservations and Reservation.query.count() == 0:
        for item in seed_reservations:
            db.session.add(
                Reservation(
                    passengerName=item["passengerName"],
                    seatRow=parse_seat_value(item["seatRow"]),
                    seatColumn=parse_seat_value(item["seatColumn"], COLUMN_MAP),
                    eTicketNumber=item["eTicketNumber"],
                )
            )

    db.session.commit()


# --- Seating Chart & Pricing ---

def get_cost_matrix():
    return [[100, 75, 50, 100] for _ in range(12)]


def get_seat_price(seat_row, seat_column):
    prices = get_cost_matrix()
    if not (0 <= seat_row < len(prices) and 0 <= seat_column < len(prices[0])):
        raise ValueError("Choose a row from 1 to 12 and a column from A to D.")
    return prices[seat_row][seat_column]


def get_seating_report(reservations):
    reserved_seats = {
        (reservation.seatRow, reservation.seatColumn)
        for reservation in reservations
    }
    seating_chart = []
    total_sales = 0

    for row, prices in enumerate(get_cost_matrix()):
        seats = []
        for column, index in COLUMN_MAP.items():
            reserved = (row, index) in reserved_seats
            price = prices[index]
            seats.append({"column": column, "price": price, "reserved": reserved})
            if reserved:
                total_sales += price
        seating_chart.append(seats)

    return {"seating_chart": seating_chart, "total_sales": total_sales}


def render_reservation_form(error=None):
    report = get_seating_report(get_all_reservations())
    return render_template(
        "reserve_seat.html", seating_chart=report["seating_chart"], error=error
    )


# --- Routes ---

@app.route("/")
def home():
    return render_template("index.html")


@app.route("/reserve")
def reserve():
    return render_reservation_form()


@app.route("/submit_reservation", methods=["POST"])
def submit_reservation():
    first_name = request.form["first_name"]
    last_name = request.form["last_name"]
    raw_row = request.form["seat_row"]
    raw_col = request.form["seat_column"]

    # The form displays rows 1–12, but the starter database stores rows 0–11.
    try:
        seat_row = parse_seat_value(raw_row) - 1
        seat_column = parse_seat_value(raw_col, COLUMN_MAP)
        seat_price = get_seat_price(seat_row, seat_column)
    except ValueError:
        return render_reservation_form(
            "Choose a row from 1 to 12 and a column from A to D."
        ), 400

    if is_seat_taken(seat_row, seat_column):
        return render_reservation_form("That seat is already reserved."), 409

    reservation_code = generate_ticket_code()

    create_reservation(
        first_name=first_name,
        last_name=last_name,
        seat_row=seat_row,
        seat_column=seat_column,
        reservation_code=reservation_code,
    )

    return render_template(
        "reservation_success.html",
        first_name=first_name,
        last_name=last_name,
        seat_row=raw_row,
        seat_column=raw_col,
        seat_price=seat_price,
        reservation_code=reservation_code,
    )


if __name__ == "__main__":
    with app.app_context():
        load_initial_data()
    app.run(debug=True)