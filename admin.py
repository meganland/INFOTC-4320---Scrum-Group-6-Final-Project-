import os
from functools import wraps
from flask import render_template, request, redirect, url_for, session


def register_admin(app, db, Admin, Reservation, get_seating_report, get_cost_matrix, column_map):
    if not app.secret_key:
        app.secret_key = os.environ.get("SECRET_KEY", "trip-reservation-dev-key")

    # --- Admin Helpers ---

    def get_column_letter(seat_column):
        for letter, index in column_map.items():
            if index == seat_column:
                return letter
        return "?"

    def validate_admin(username, password):
        admin = Admin.query.filter_by(username=username.strip()).first()
        return admin is not None and admin.password == password

    def delete_reservation(res_id):
        reservation = Reservation.query.get(res_id)
        if reservation is None:
            return False
        db.session.delete(reservation)
        db.session.commit()
        return True

    def admin_required(view):
        @wraps(view)
        def wrapped(*args, **kwargs):
            if "admin_user" not in session:
                return redirect(url_for("admin_login"))
            return view(*args, **kwargs)
        return wrapped

    # --- Admin Routes ---

    @app.route("/admin", methods=["GET", "POST"])
    def admin_login():
        if request.method == "GET":
            if "admin_user" in session:
                return redirect(url_for("admin_dashboard"))
            return render_template("admin_login.html")

        username = request.form.get("username", "")
        password = request.form.get("password", "")

        if not username.strip() or not password:
            return render_template(
                "admin_login.html", error="Enter both a username and password."
            ), 400

        if not validate_admin(username, password):
            return render_template(
                "admin_login.html", error="Invalid username or password."
            ), 401

        session["admin_user"] = username.strip()
        return redirect(url_for("admin_dashboard"))

    @app.route("/admin/dashboard")
    @admin_required
    def admin_dashboard():
        reservations = Reservation.query.order_by(
            Reservation.seatRow, Reservation.seatColumn
        ).all()
        report = get_seating_report(reservations)
        prices = get_cost_matrix()

        reservation_list = [
            {
                "id": r.id,
                "name": r.passengerName,
                "row": r.seatRow + 1,
                "column": get_column_letter(r.seatColumn),
                "code": r.eTicketNumber,
                "price": prices[r.seatRow][r.seatColumn],
            }
            for r in reservations
        ]

        return render_template(
            "admin_dashboard.html",
            admin_user=session["admin_user"],
            seating_chart=report["seating_chart"],
            total_sales=report["total_sales"],
            reservations=reservation_list,
            message=request.args.get("message"),
        )

    @app.route("/admin/delete/<int:res_id>", methods=["POST"])
    @admin_required
    def admin_delete(res_id):
        if delete_reservation(res_id):
            message = "Reservation deleted."
        else:
            message = "Reservation not found."
        return redirect(url_for("admin_dashboard", message=message))

    @app.route("/admin/logout")
    def admin_logout():
        session.pop("admin_user", None)
        return redirect(url_for("home"))


if __name__ == "__main__":
    import app as main

    register_admin(
        main.app, main.db, main.Admin, main.Reservation,
        main.get_seating_report, main.get_cost_matrix, main.COLUMN_MAP,
    )
    with main.app.app_context():
        main.load_initial_data()
    main.app.run(debug=True)
