import os

from cs50 import SQL
from flask import Flask, flash, redirect, render_template, request, session
from flask_session import Session
from werkzeug.security import check_password_hash, generate_password_hash

from helpers import apology, login_required, lookup, usd

# Configure application
app = Flask(__name__)

# Custom filter
app.jinja_env.filters["usd"] = usd

# Configure session to use filesystem (instead of signed cookies)
app.config["SESSION_PERMANENT"] = False
app.config["SESSION_TYPE"] = "filesystem"
Session(app)

# Configure CS50 Library to use SQLite database
db = SQL("sqlite:///finance.db")


@app.after_request
def after_request(response):
    """Ensure responses aren't cached"""
    response.headers["Cache-Control"] = "no-cache, no-store, must-revalidate"
    response.headers["Expires"] = 0
    response.headers["Pragma"] = "no-cache"
    return response


@app.route("/")
@login_required
def index():
    """Show portfolio of stocks"""
    #define user id by session
    user_id = session["user_id"]
    #get infomration from user table
    index_stock = db.execute("SELECT symbol, price, SUM(share) as total_share FROM transactions WHERE user_id = ? GROUP BY symbol", user_id)
    #get how much cash the user has from the table
    cash = db.execute("SELECT cash FROM users WHERE id = ?", user_id)[0]["cash"]
    #set total = set at first
    total = cash
    #and then subtract by total price of stocks
    for stock in index_stock:
        total += stock["price"] * stock["total_share"]
    #return index with overview information
    return render_template("index.html", index_stock = index_stock, cash = cash, total = total)


@app.route("/buy", methods=["GET", "POST"])
@login_required
def buy():
    """Buy shares of stock"""
    #after entering buy
    if request.method == "POST":
        #teaching python symbol from the form
        symbol = request.form.get("symbol")
        #get information about the symbol
        item = lookup(symbol)
        # if any symbol wasn't filled, apologize
        if not symbol:
            return apology("Please fill out a symbol")
        # if no information about the input symbol was found, apologize
        elif not item:
            return apology("The symbol was not found")
        #try to define share as integer
        try:
            share = int(request.form.get("shares"))
        # if share wasn't integer, apologize
        except:
            return apology("Share must be an interger")
        #integer has to be more than 1
        if share < 1:
            return apology("Share must be more than 1")
        #define user id by session
        user_id = session["user_id"]
        # find out the cash left from the user table
        cash = db.execute("SELECT cash FROM users WHERE id = ?", user_id)[0]["cash"]
        #teach python information from the form in html
        item_symbol = item["symbol"]
        item_price = item["price"]
        total_price = item_price * share
        #you can't buy a stock if you don't have money
        if cash < total_price:
            return apology ("Not enough cash")
        else:
            #update the table so that the amount of cash left is also newed
            db.execute("UPDATE users SET cash = ? WHERE id = ?", cash - total_price, user_id)
            #record the transaction in the table
            db.execute("INSERT INTO transactions (user_id, share, symbol, price, type) VALUES (?,?,?,?,?)", user_id, share, item_symbol, item_price, 'buy')
        return redirect("/")
    else:
        # when buy is clicked for the first time
        return render_template("buy.html")


@app.route("/history")
@login_required
def history():
    """Show history of transactions"""
    user_id = session["user_id"]
    transactions  = db.execute("SELECT type, symbol, price, share, time FROM transactions WHERE user_id = ?", user_id)
    return render_template("history.html", transactions=transactions)


@app.route("/login", methods=["GET", "POST"])
def login():
    """Log user in"""

    # Forget any user_id
    session.clear()

    # User reached route via POST (as by submitting a form via POST)
    if request.method == "POST":
        # Ensure username was submitted
        if not request.form.get("username"):
            return apology("must provide username", 403)

        # Ensure password was submitted
        elif not request.form.get("password"):
            return apology("must provide password", 403)

        # Query database for username
        rows = db.execute(
            "SELECT * FROM users WHERE username = ?", request.form.get("username")
        )

        # Ensure username exists and password is correct
        if len(rows) != 1 or not check_password_hash(
            rows[0]["hash"], request.form.get("password")
        ):
            return apology("invalid username and/or password", 403)

        # Remember which user has logged in
        session["user_id"] = rows[0]["id"]

        # Redirect user to home page
        return redirect("/")

    # User reached route via GET (as by clicking a link or via redirect)
    else:
        return render_template("login.html")


@app.route("/logout")
def logout():
    """Log user out"""

    # Forget any user_id
    session.clear()

    # Redirect user to login form
    return redirect("/")

@app.route("/change", methods=["GET", "POST"])
def change_password():
    """change password"""
    if request.method=="POST":
        username = request.form.get("username")
        old_password = request.form.get("old_password")
        new_password = request.form.get("new_password")
        if not username:
            return apology("must provide username", 403)
        # Ensure password was submitted
        elif not old_password:
            return apology("must provide old password", 403)
        elif not new_password:
            return apology("must provide new password", 403)
        rows = db.execute("SELECT * FROM users WHERE username = ?", username)

        # Check if user exists and the old password is correct
        if len(rows) != 1 or not check_password_hash(rows[0]["hash"], old_password):
            return apology("Invalid username and/or password", 403)

        # Check that the new password is different from the old password
        if check_password_hash(rows[0]["hash"], new_password):
            return apology("New password cannot be the same as the old password", 403)

        user_id = rows[0]["id"]
        # Hash the new password
        new_hash = generate_password_hash(new_password)

        # Update the user's password in the database
        db.execute("UPDATE users SET hash = ? WHERE id = ?", new_hash, user_id)

        # Flash success message
        flash("Password changed successfully!")

        # Redirect to the home page
        return redirect("/")
    else:
        return render_template("change.html")

@app.route("/quote", methods=["GET", "POST"])
@login_required
def quote():
    """Get stock quote."""
    #after entering a symbol
    if request.method == "POST":
        # teach python symnol in the form means symbol
        symbol = request.form.get("symbol")
        # if no symbol, apologize
        if not symbol:
            return apology("Enter a symbol")
        # input information from lookup function
        item = lookup(symbol)
        #if the symbol was not supported, apologize
        if not item:
            return apology("The symbol was not found")
        #show the currrent stock price
        return render_template("stock.html", stock=item)
    else:
        # when quote link was clicked
        return render_template("quote.html")

@app.route("/register", methods=["GET", "POST"])
def register():
    """Register user"""
    #after the form was sent
    if request.method == "POST":
        #teaching python the what data mean
        username = request.form.get('username')
        password = request.form.get('password')
        confirmation = request.form.get('confirmation')
        # if username isn't filled out, apologize
        if not username:
            return apology("Please register your username")
        # if password isn't filled out, apologize
        elif not password:
            return apology("Please register your password")
        # if confirmation isn't filled out, apologize
        elif not confirmation:
            return apology("Don't forget to confirm your password")
        #if the password and confirmation doesn't match, apologize
        if password != confirmation:
            return apology("Confirmed password doesn't match to the password")

        # Check if the username already exists
        existing_user = db.execute("SELECT * FROM users WHERE username = ?", username)
        if len(existing_user) > 0:
            return apology("Username already exists")
        #create a hash password
        hash = generate_password_hash(password)
        # insert data into the table
        db.execute("INSERT INTO users (username, hash) VALUES (?,?)", username, hash)
        return redirect ('/')
    # when users first visit to register and click the register link
    else:
        return render_template("register.html")


@app.route("/sell", methods=["GET", "POST"])
@login_required
def sell():
    """Sell shares of stock"""
    user_id = session["user_id"]
    if request.method == "POST":

        symbol = request.form.get("symbol")
        share = request.form.get("shares")

        if not share:
            return apology("Please enter the number of share")
        try:
            share = int(request.form.get("shares"))
        except:
            return apology("The share has to be number")
        if share < 1:
            return apology("Shares must be a positive integer")

        item_price = lookup(symbol)["price"]
        earn = share * item_price

        share_own = db.execute("SELECT SUM(share) as total_share FROM transactions WHERE user_id = ? AND symbol = ? GROUP BY symbol", user_id, symbol)[0]['total_share']

        if share_own < share:
            return apology ("Not enough share")
        current_cash = db.execute("SELECT cash FROM users WHERE id = ?", user_id)[0]["cash"]
        db.execute ("UPDATE users SET cash = ? WHERE id = ?", current_cash + earn, user_id)
        db.execute("INSERT INTO transactions (user_id, share, symbol, price, type) VALUES (?, ?, ?, ?, ?)", user_id, -share, symbol, item_price, "sell")
        return redirect("/")

    else:
       symbols = db.execute("SELECT symbol FROM transactions WHERE user_id = ? GROUP BY symbol", user_id)
       return render_template("sell.html", symbols = symbols)

