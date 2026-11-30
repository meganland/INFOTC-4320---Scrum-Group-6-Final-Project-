
from flask import Flask, render_template, request
import random
import string

app = Flask(__name__)

@app.route("/")
def home():
    return render_template("index.html")


@app.route("/reserve")
def reserve():
    return render_template("reserve_seat.html")

@app.route("/submit_reservation", methods=["POST"])
def submit_reservation():
    first_name = request.form["first_name"]
    last_name = request.form["last_name"]
    seat_row = request.form["seat_row"]
    seat_column = request.form["seat_column"]
    reservation_code = ''.join(
        random.choices(
            string.ascii_uppercase + string.digits,
            k=8
        )
    )

    return render_template(
        "reservation_success.html",
        first_name=first_name,
        last_name=last_name,
        seat_row=seat_row,
        seat_column=seat_column,
        reservation_code=reservation_code
    )

if __name__ == "__main__":
    app.run(debug=True)