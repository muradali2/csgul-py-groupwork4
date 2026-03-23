"""main cli for the coursework system"""

import os
import pandas as pd

from date_utils import (
    date_string_to_serial,
    serial_to_date_string,
    get_day_name,
    get_week_start,
)
from importers import import_outlet_history, import_update_file, outlet_username, normalise_outlet_name
from storage import (
    DATA_DIR,
    load_all,
    save_all,
    deduplicate_tables,
    empty_state_df,
    get_state_value,
    set_state_value,
)


class CourseworkSystem:
    """hold tables & menus"""

    def __init__(self, data_dir=DATA_DIR):
        self.data_dir = data_dir
        self.tables = load_all(data_dir)
        self.bootstrap_admin_account()

    # helpers
    def bootstrap_admin_account(self):
        """keep admin acc """
        users = self.tables["users"].copy()
        admin_mask = users["user_id"].astype(str) == "ITAdmin"
        if admin_mask.any():
            users.loc[admin_mask, "password"] = "Admin"
            users.loc[admin_mask, "role"] = "admin"
            users.loc[admin_mask, "outlet"] = ""
        else:
            users = pd.concat(
                [
                    users,
                    pd.DataFrame(
                        [{"user_id": "ITAdmin", "password": "Admin", "role": "admin", "outlet": ""}]
                    ),
                ],
                ignore_index=True,
            )
        self.tables["users"] = users
        self.save()

    def save(self):
        """save all data """
        self.tables = deduplicate_tables(self.tables)
        save_all(self.tables, self.data_dir)

    def get_current_date_serial(self):
        """get  current business date"""
        value = get_state_value(self.tables["state"], "current_date_serial")
        if value is None or str(value).strip() == "":
            return None
        return int(float(value))

    def set_current_date_serial(self, serial):
        """set bsns date"""
        self.tables["state"] = set_state_value(self.tables["state"], "current_date_serial", int(serial))
        self.save()

    def current_date_text(self):
        """date text for menus"""
        current = self.get_current_date_serial()
        if current is None:
            return "Not set"
        return f"{serial_to_date_string(current)} ({get_day_name(current)})"

    def is_true(self, value):
        return str(value).strip().lower() == "true"

    def format_boolean(self, value):
        return "Yes" if self.is_true(value) else "No"

    def print_section(self, title):
        print(f"\n{'=' * 12} {title} {'=' * 12}")

    def display_df(self, df, empty_message="No rows to display."):
        if df is None or df.empty:
            print(empty_message)
            return
        print(df.to_string(index=False))

    def prompt_nonempty(self, message):
        while True:
            value = input(message).strip()
            if value != "":
                return value
            print("Please enter a value.")

    def prompt_int(self, message, minimum=None):
        while True:
            value = input(message).strip()
            try:
                number = int(value)
                if minimum is not None and number < minimum:
                    print(f"Please enter an integer greater than or equal to {minimum}.")
                    continue
                return number
            except ValueError:
                print("Please enter an integer.")

    def prompt_date_serial(self, message):
        while True:
            value = input(message).strip()
            try:
                return date_string_to_serial(value)
            except Exception as error:
                print(f"Invalid date: {error}")

    def prompt_choice(self, message, valid_choices):
        valid = [str(choice) for choice in valid_choices]
        while True:
            choice = input(message).strip()
            if choice in valid:
                return choice
            print(f"Please choose one of: {', '.join(valid)}")

    def prompt_yes_no(self, message, default=None):
        suffix = " [y/n]: "
        if default == "y":
            suffix = " [Y/n]: "
        elif default == "n":
            suffix = " [y/N]: "

        while True:
            choice = input(message + suffix).strip().lower()
            if choice == "" and default in {"y", "n"}:
                return default == "y"
            if choice in {"y", "yes"}:
                return True
            if choice in {"n", "no"}:
                return False
            print("Please answer y or n.")

    def prompt_existing_file(self, message):
        while True:
            file_path = self.prompt_nonempty(message)
            if os.path.exists(file_path) and os.path.isfile(file_path):
                return file_path
            print("That file does not exist. Please enter a valid path.")

    def prompt_product_from_list(self, products):
        if not products:
            return None
        for index, product in enumerate(products, start=1):
            print(f"{index}. {product}")
        choice = self.prompt_choice("Choose product number: ", [str(i) for i in range(1, len(products) + 1)])
        return products[int(choice) - 1]

    def prompt_weekday_in_active_week(self, week_start_serial):
        allowed_dates = []
        print("Choose a date in the current active week:")
        for offset in range(6):
            serial = week_start_serial + offset
            allowed_dates.append(serial)
            print(f"{offset + 1}. {serial_to_date_string(serial)} ({get_day_name(serial)})")
        choice = self.prompt_choice("Choice: ", [str(i) for i in range(1, 7)])
        return allowed_dates[int(choice) - 1]

    # login and users
    def login(self):
        self.print_section("Login")
        user_id = input("User id: ").strip()
        password = input("Password: ").strip()

        users = self.tables["users"].copy()
        matches = users[(users["user_id"].astype(str) == user_id) & (users["password"].astype(str) == password)]
        if matches.empty:
            print("Invalid login details.")
            return None

        user_record = matches.iloc[0].to_dict()
        print(f"Welcome, {user_record['user_id']}.")
        return user_record

    def username_exists(self, user_id):
        return (self.tables["users"]["user_id"].astype(str) == str(user_id)).any()

    def list_users_summary(self):
        users = self.tables["users"].copy()
        if users.empty:
            return pd.DataFrame(columns=["user_id", "role", "outlet"])
        return users[["user_id", "role", "outlet"]].sort_values(["role", "user_id"]).reset_index(drop=True)

    # lists and summaries
    def list_products(self):
        products = self.tables["products"]["product"].dropna().astype(str).tolist()
        return sorted(set(products))

    def list_outlets(self):
        outlets_from_weekly = self.tables["weekly"]["outlet"].dropna().astype(str).tolist()
        outlets_from_users = self.tables["users"]["outlet"].dropna().astype(str).tolist()
        outlets = [x for x in outlets_from_weekly + outlets_from_users if x != ""]
        return sorted(set(outlets))

    def get_active_week_start(self):
        current_serial = self.get_current_date_serial()
        if current_serial is None:
            return None
        return get_week_start(current_serial)

    def get_weekly_rows(self, outlet, week_start_serial):
        weekly = self.tables["weekly"].copy()
        if weekly.empty:
            return weekly
        mask = (weekly["outlet"].astype(str) == outlet) & (weekly["week_start_serial"].astype(float).astype(int) == int(week_start_serial))
        return weekly.loc[mask].copy()

    def get_active_week_rows(self, outlet=None):
        week_start_serial = self.get_active_week_start()
        if week_start_serial is None:
            return pd.DataFrame(columns=self.tables["weekly"].columns)
        weekly = self.tables["weekly"].copy()
        if weekly.empty:
            return weekly
        weekly = weekly[weekly["week_start_serial"].astype(float).astype(int) == int(week_start_serial)].copy()
        if outlet is not None:
            weekly = weekly[weekly["outlet"].astype(str) == str(outlet)].copy()
        return weekly

    def calculate_sales_so_far(self, outlet, week_start_serial, up_to_date_serial=None):
        sales = self.tables["sales"].copy()
        if sales.empty:
            return pd.DataFrame(columns=["product", "sales_qty"])

        mask = (
            (sales["outlet"].astype(str) == outlet)
            & (sales["week_start_serial"].astype(float).astype(int) == int(week_start_serial))
        )
        subset = sales.loc[mask].copy()
        if up_to_date_serial is not None:
            subset = subset[subset["date_serial"].astype(float).astype(int) <= int(up_to_date_serial)]

        if subset.empty:
            return pd.DataFrame(columns=["product", "sales_qty"])

        return subset.groupby("product", as_index=False)["sales_qty"].sum()

    def get_week_summary_df(self, outlet=None):
        weekly = self.tables["weekly"].copy()
        if weekly.empty:
            return pd.DataFrame(columns=["week_start", "outlet", "product", "price", "delivery_qty", "opening_stock", "weekly_sales", "closing_stock", "verified", "processed"])

        if outlet is not None:
            weekly = weekly[weekly["outlet"].astype(str) == str(outlet)].copy()
        if weekly.empty:
            return pd.DataFrame(columns=["week_start", "outlet", "product", "price", "delivery_qty", "opening_stock", "weekly_sales", "closing_stock", "verified", "processed"])

        summaries = []
        for _, row in weekly.iterrows():
            week_start_serial = int(float(row["week_start_serial"]))
            row_outlet = str(row["outlet"])
            product = str(row["product"])
            sales = self.calculate_sales_so_far(row_outlet, week_start_serial)
            sales_match = sales[sales["product"].astype(str) == product]
            sold_qty = int(sales_match["sales_qty"].iloc[0]) if not sales_match.empty else 0
            opening_stock = int(float(row["opening_stock"]))
            summaries.append({
                "week_start": serial_to_date_string(week_start_serial),
                "outlet": row_outlet,
                "product": product,
                "price": row["price"],
                "delivery_qty": int(float(row["delivery_qty"])),
                "opening_stock": opening_stock,
                "weekly_sales": sold_qty,
                "closing_stock": opening_stock - sold_qty,
                "verified": self.format_boolean(row["verified"]),
                "processed": self.format_boolean(row["processed"]),
            })
        return pd.DataFrame(summaries).sort_values(["week_start", "outlet", "product"]).reset_index(drop=True)

    def get_active_week_status_df(self):
        weekly = self.get_active_week_rows()
        if weekly.empty:
            return pd.DataFrame(columns=["outlet", "products", "verified", "processed"])

        rows = []
        for outlet, group in weekly.groupby("outlet"):
            rows.append({
                "outlet": outlet,
                "products": len(group),
                "verified": "Yes" if group["verified"].apply(self.is_true).all() else "No",
                "processed": "Yes" if group["processed"].apply(self.is_true).all() else "No",
            })
        return pd.DataFrame(rows).sort_values("outlet").reset_index(drop=True)

    def show_system_summary(self):
        self.print_section("System Summary")
        print(f"Data folder: {os.path.abspath(self.data_dir)}")
        print(f"Business date: {self.current_date_text()}")
        print(f"Outlets loaded: {len(self.list_outlets())}")
        print(f"Products loaded: {len(self.list_products())}")
        print(f"User accounts: {len(self.tables['users'])}")

        active_week_start = self.get_active_week_start()
        if active_week_start is None:
            print("Active week: not available until business date is set.")
        else:
            print(f"Active week starts: {serial_to_date_string(active_week_start)}")
            status_df = self.get_active_week_status_df()
            self.display_df(status_df, "No active week rows are loaded.")

    #admin stuff
    def create_new_system_from_outlet(self):
        file_path = self.prompt_existing_file("Path to outlet CSV file: ")
        outlet_name = normalise_outlet_name(self.prompt_nonempty("Outlet name (e.g. Outlet1): "))
        file_format = self.prompt_choice("File format (1 or 2): ", ["1", "2"])
        password = self.prompt_nonempty(f"Password for {outlet_username(outlet_name)}: ")

        try:
            sales_df, weekly_df, products_df = import_outlet_history(file_path, outlet_name, file_format)
        except Exception as error:
            print(f"Could not import outlet file: {error}")
            return

        self.tables["products"] = products_df.copy()
        self.tables["sales"] = sales_df.copy()
        self.tables["weekly"] = weekly_df.copy()

        users = self.tables["users"].copy()
        users = users[users["role"].astype(str).isin(["admin", "headoffice"])].copy()
        users = users[users["user_id"].astype(str) != outlet_username(outlet_name)]
        users = pd.concat(
            [
                users,
                pd.DataFrame(
                    [{
                        "user_id": outlet_username(outlet_name),
                        "password": password,
                        "role": "outlet",
                        "outlet": outlet_name,
                    }]
                ),
            ],
            ignore_index=True,
        )
        self.tables["users"] = users

        if not sales_df.empty:
            next_date = int(sales_df["date_serial"].astype(float).max()) + 1
        elif not weekly_df.empty:
            next_date = int(weekly_df["week_start_serial"].astype(float).max())
        else:
            next_date = None

        self.tables["state"] = empty_state_df()
        if next_date is not None:
            self.tables["state"] = set_state_value(self.tables["state"], "current_date_serial", next_date)

        self.save()
        print(f"System created using {outlet_name}.")
        if next_date is not None:
            print(f"Business date set to {serial_to_date_string(next_date)} ({get_day_name(next_date)}).")
        print(f"Imported {len(sales_df)} sales rows and {len(weekly_df)} weekly rows.")

    def add_outlet(self):
        file_path = self.prompt_existing_file("Path to outlet CSV file: ")
        outlet_name = normalise_outlet_name(self.prompt_nonempty("Outlet name (e.g. Outlet2): "))
        file_format = self.prompt_choice("File format (1 or 2): ", ["1", "2"])
        password = self.prompt_nonempty(f"Password for {outlet_username(outlet_name)}: ")

        try:
            sales_df, weekly_df, products_df = import_outlet_history(file_path, outlet_name, file_format)
        except Exception as error:
            print(f"Could not import outlet file: {error}")
            return

        self.tables["sales"] = self.tables["sales"][self.tables["sales"]["outlet"].astype(str) != outlet_name]
        self.tables["weekly"] = self.tables["weekly"][self.tables["weekly"]["outlet"].astype(str) != outlet_name]
        self.tables["sales"] = pd.concat([self.tables["sales"], sales_df], ignore_index=True)
        self.tables["weekly"] = pd.concat([self.tables["weekly"], weekly_df], ignore_index=True)
        self.tables["products"] = pd.concat([self.tables["products"], products_df], ignore_index=True)

        users = self.tables["users"].copy()
        users = users[users["user_id"].astype(str) != outlet_username(outlet_name)]
        users = pd.concat(
            [
                users,
                pd.DataFrame(
                    [{
                        "user_id": outlet_username(outlet_name),
                        "password": password,
                        "role": "outlet",
                        "outlet": outlet_name,
                    }]
                ),
            ],
            ignore_index=True,
        )
        self.tables["users"] = users

        self.save()
        print(f"{outlet_name} added successfully.")
        print(f"Imported {len(sales_df)} sales rows and {len(weekly_df)} weekly rows for {outlet_name}.")

    def add_product(self):
        product = self.prompt_nonempty("Product name: ")
        if product in self.list_products():
            print("That product already exists.")
            return
        self.tables["products"] = pd.concat(
            [self.tables["products"], pd.DataFrame([{"product": product}])],
            ignore_index=True,
        )
        self.save()
        print(f"{product} added to products list.")

    def create_head_office_user(self):
        user_id = self.prompt_nonempty("Head office username: ")
        if self.username_exists(user_id):
            print("That username already exists.")
            return
        password = self.prompt_nonempty("Password: ")
        self.tables["users"] = pd.concat(
            [
                self.tables["users"],
                pd.DataFrame([{"user_id": user_id, "password": password, "role": "headoffice", "outlet": ""}]),
            ],
            ignore_index=True,
        )
        self.save()
        print("Head office account created.")

    def reset_password(self):
        user_id = self.prompt_nonempty("User id to reset: ")
        mask = self.tables["users"]["user_id"].astype(str) == user_id
        if not mask.any():
            print("User not found.")
            return
        self.tables["users"].loc[mask, "password"] = "Password"
        self.save()
        print("Password reset to Password.")

    def set_business_date(self):
        serial = self.prompt_date_serial("Enter current business date (dd/mm/yyyy): ")
        self.set_current_date_serial(serial)
        print(f"Business date set to {serial_to_date_string(serial)} ({get_day_name(serial)}).")

    def view_users(self):
        self.print_section("User Accounts")
        self.display_df(self.list_users_summary(), "No user accounts are stored.")

    # stock and sales helpers
    def get_current_stock_table(self, outlet):
        current_serial = self.get_current_date_serial()
        if current_serial is None:
            print("Business date has not been set.")
            return pd.DataFrame()

        week_start_serial = get_week_start(current_serial)
        weekly = self.get_weekly_rows(outlet, week_start_serial)
        if weekly.empty:
            print("No active week stock/pricing data exists. Process the Sunday update file first.")
            return pd.DataFrame()

        sales_so_far = self.calculate_sales_so_far(outlet, week_start_serial, current_serial)
        merged = weekly.merge(sales_so_far, on="product", how="left")
        merged["sales_qty"] = merged["sales_qty"].fillna(0).astype(int)
        merged["opening_stock"] = merged["opening_stock"].astype(float).astype(int)
        merged["delivery_qty"] = merged["delivery_qty"].astype(float).astype(int)
        merged["current_stock"] = merged["opening_stock"] - merged["sales_qty"]
        merged["verified"] = merged["verified"].apply(self.format_boolean)
        merged["processed"] = merged["processed"].apply(self.format_boolean)
        return merged[["product", "price", "opening_stock", "delivery_qty", "sales_qty", "current_stock", "verified", "processed"]].sort_values("product").reset_index(drop=True)

    def get_previous_week_closing_stock(self, outlet, product, active_week_start_serial):
        weekly = self.tables["weekly"].copy()
        if weekly.empty:
            return 0

        historical = weekly[
            (weekly["outlet"].astype(str) == outlet)
            & (weekly["product"].astype(str) == product)
            & (weekly["week_start_serial"].astype(float).astype(int) < int(active_week_start_serial))
        ].copy()

        if historical.empty:
            return 0

        latest_week = int(historical["week_start_serial"].astype(float).max())
        row = historical[historical["week_start_serial"].astype(float).astype(int) == latest_week].iloc[0]

        sales = self.calculate_sales_so_far(outlet, latest_week)
        sales_match = sales[sales["product"].astype(str) == product]
        sold_qty = int(sales_match["sales_qty"].iloc[0]) if not sales_match.empty else 0

        closing_stock = int(float(row["opening_stock"])) - sold_qty
        return closing_stock

    def reset_verification_after_sales_change(self, outlet, week_start_serial):
        mask = (
            (self.tables["weekly"]["outlet"].astype(str) == outlet)
            & (self.tables["weekly"]["week_start_serial"].astype(float).astype(int) == int(week_start_serial))
        )
        if mask.any() and self.tables["weekly"].loc[mask, "verified"].apply(self.is_true).any():
            self.tables["weekly"].loc[mask, "verified"] = False
            print("Weekly verification was reset because sales data changed.")

    def save_sales_for_date(self, outlet, date_serial, product, quantity):
        week_start_serial = get_week_start(date_serial)
        new_row = pd.DataFrame(
            [{
                "date_serial": date_serial,
                "week_start_serial": week_start_serial,
                "outlet": outlet,
                "product": product,
                "sales_qty": quantity,
            }]
        )

        sales = self.tables["sales"].copy()
        sales = sales[
            ~(
                (sales["date_serial"].astype(float).astype(int) == int(date_serial))
                & (sales["outlet"].astype(str) == outlet)
                & (sales["product"].astype(str) == product)
            )
        ]
        sales = pd.concat([sales, new_row], ignore_index=True)
        self.tables["sales"] = sales
        self.reset_verification_after_sales_change(outlet, week_start_serial)
        self.save()

    def validate_sale_against_stock(self, outlet, product, date_serial, quantity):
        week_start_serial = get_week_start(date_serial)
        stock_table = self.get_current_stock_table(outlet)
        if stock_table.empty:
            return False

        stock_row = stock_table[stock_table["product"].astype(str) == product]
        if stock_row.empty:
            print("Invalid product for this outlet/week.")
            return False

        current_stock = int(float(stock_row.iloc[0]["current_stock"]))
        existing_sale = self.tables["sales"][
            (self.tables["sales"]["outlet"].astype(str) == outlet)
            & (self.tables["sales"]["product"].astype(str) == product)
            & (self.tables["sales"]["date_serial"].astype(float).astype(int) == int(date_serial))
        ]
        existing_qty = int(existing_sale.iloc[0]["sales_qty"]) if not existing_sale.empty else 0
        adjusted_available = current_stock + existing_qty
        if quantity > adjusted_available:
            print(f"Cannot save {quantity}. Available stock after allowing for replacement edit is {adjusted_available}.")
            return False
        return True

    #outlet stuff
    def add_daily_sales(self, outlet):
        current_serial = self.get_current_date_serial()
        if current_serial is None:
            print("Business date has not been set.")
            return

        day_name = get_day_name(current_serial)
        if day_name == "Sunday":
            print("Daily sales can only be entered Monday to Saturday.")
            return

        week_start_serial = get_week_start(current_serial)
        weekly_rows = self.get_weekly_rows(outlet, week_start_serial)
        if weekly_rows.empty:
            print("No active week exists for this outlet. Process the Sunday update file first.")
            return

        if weekly_rows["processed"].apply(self.is_true).any():
            print("This week has already been processed and can no longer be edited.")
            return

        products = sorted(weekly_rows["product"].astype(str).tolist())
        print("Products for this outlet and week:")
        product = self.prompt_product_from_list(products)
        quantity = self.prompt_int("Sales quantity: ", minimum=0)

        if not self.validate_sale_against_stock(outlet, product, current_serial, quantity):
            return

        self.save_sales_for_date(outlet, current_serial, product, quantity)
        print(f"Daily sales saved for {serial_to_date_string(current_serial)}.")

    def edit_current_week_sales(self, outlet):
        current_serial = self.get_current_date_serial()
        if current_serial is None:
            print("Business date has not been set.")
            return

        week_start_serial = get_week_start(current_serial)
        weekly_rows = self.get_weekly_rows(outlet, week_start_serial)
        if weekly_rows.empty:
            print("No active week exists for this outlet. Process the Sunday update file first.")
            return

        if weekly_rows["processed"].apply(self.is_true).any():
            print("This week has already been processed and can no longer be edited.")
            return

        edit_date_serial = self.prompt_weekday_in_active_week(week_start_serial)
        products = sorted(weekly_rows["product"].astype(str).tolist())
        print("Products for this outlet and week:")
        product = self.prompt_product_from_list(products)

        existing_sale = self.tables["sales"][
            (self.tables["sales"]["outlet"].astype(str) == outlet)
            & (self.tables["sales"]["product"].astype(str) == product)
            & (self.tables["sales"]["date_serial"].astype(float).astype(int) == int(edit_date_serial))
        ]
        if not existing_sale.empty:
            print(f"Existing quantity on {serial_to_date_string(edit_date_serial)}: {int(existing_sale.iloc[0]['sales_qty'])}")
        else:
            print(f"No existing sales row for {serial_to_date_string(edit_date_serial)}. A new row will be created.")

        quantity = self.prompt_int("New sales quantity: ", minimum=0)
        if not self.validate_sale_against_stock(outlet, product, edit_date_serial, quantity):
            return

        self.save_sales_for_date(outlet, edit_date_serial, product, quantity)
        print(f"Daily sales updated for {serial_to_date_string(edit_date_serial)}.")

    def verify_week(self, outlet):
        current_serial = self.get_current_date_serial()
        if current_serial is None:
            print("Business date has not been set.")
            return

        if get_day_name(current_serial) != "Saturday":
            print("Weekly verification is only allowed on Saturday.")
            return

        week_start_serial = get_week_start(current_serial)
        mask = (
            (self.tables["weekly"]["outlet"].astype(str) == outlet)
            & (self.tables["weekly"]["week_start_serial"].astype(float).astype(int) == int(week_start_serial))
        )
        if not mask.any():
            print("No active week found for this outlet.")
            return

        processed_mask = mask & self.tables["weekly"]["processed"].apply(self.is_true)
        if processed_mask.any():
            print("This week has already been processed.")
            return

        self.tables["weekly"].loc[mask, "verified"] = True
        self.save()
        print("Weekly data verified and ready for head office processing.")

    def view_old_data(self, outlet):
        print("\n1. Weekly summary")
        print("2. Daily sales rows")
        choice = self.prompt_choice("Choice: ", ["1", "2"])

        if choice == "1":
            summary_df = self.get_week_summary_df(outlet=outlet)
            summary_df = summary_df.drop(columns=["outlet"])
            self.display_df(summary_df, "No weekly history for this outlet.")
            return

        sales = self.tables["sales"].copy()
        sales = sales[sales["outlet"].astype(str) == outlet].copy()
        if sales.empty:
            print("No sales history for this outlet.")
            return
        sales["date"] = sales["date_serial"].astype(float).astype(int).apply(serial_to_date_string)
        self.display_df(
            sales[["date", "product", "sales_qty"]].sort_values(["date", "product"]).reset_index(drop=True),
            "No sales history for this outlet.",
        )

    # head office
    def view_head_office_data(self):
        print("\n1. View active week outlet status")
        print("2. View all weekly rows")
        print("3. View one outlet's current stock")
        print("4. View all current stock")
        print("5. View weekly summary across all outlets")
        choice = self.prompt_choice("Choice: ", ["1", "2", "3", "4", "5"])

        if choice == "1":
            status_df = self.get_active_week_status_df()
            self.display_df(status_df, "No active week data loaded.")
            return

        if choice == "2":
            weekly = self.tables["weekly"].copy()
            if weekly.empty:
                print("No weekly data loaded.")
                return
            weekly["week_start"] = weekly["week_start_serial"].astype(float).astype(int).apply(serial_to_date_string)
            weekly["verified"] = weekly["verified"].apply(self.format_boolean)
            weekly["processed"] = weekly["processed"].apply(self.format_boolean)
            self.display_df(
                weekly[["week_start", "outlet", "product", "price", "delivery_qty", "opening_stock", "verified", "processed"]]
                .sort_values(["week_start", "outlet", "product"]) 
                .reset_index(drop=True),
                "No weekly data loaded.",
            )
            return

        if choice == "3":
            outlet = normalise_outlet_name(self.prompt_nonempty("Outlet name: "))
            table = self.get_current_stock_table(outlet)
            self.display_df(table, "No active week data for that outlet.")
            return

        if choice == "4":
            outlets = self.list_outlets()
            if not outlets:
                print("No outlets are loaded.")
                return
            for outlet in outlets:
                print(f"\n--- {outlet} ---")
                table = self.get_current_stock_table(outlet)
                self.display_df(table, "No active week data.")
            return

        summary_df = self.get_week_summary_df()
        self.display_df(summary_df, "No weekly data loaded.")

    def process_saturday_report(self):
        current_serial = self.get_current_date_serial()
        if current_serial is None:
            print("Business date has not been set.")
            return

        if get_day_name(current_serial) != "Saturday":
            print("Weekly processing is only allowed on Saturday night.")
            return

        week_start_serial = get_week_start(current_serial)
        weekly = self.get_active_week_rows()
        if weekly.empty:
            print("No active week data exists.")
            return

        unverified_outlets = weekly.groupby("outlet")["verified"].apply(lambda col: not col.apply(self.is_true).all())
        unverified_outlets = unverified_outlets[unverified_outlets].index.tolist()
        if unverified_outlets:
            print("Cannot process because these outlets are not verified:")
            print(", ".join(unverified_outlets))
            return

        if weekly["processed"].apply(self.is_true).all():
            print("This week has already been processed.")
            return

        report_rows = []
        for _, row in weekly.iterrows():
            row_outlet = str(row["outlet"])
            product = str(row["product"])
            sales = self.calculate_sales_so_far(row_outlet, int(float(row["week_start_serial"])))
            sales_match = sales[sales["product"].astype(str) == product]
            sold_qty = int(sales_match["sales_qty"].iloc[0]) if not sales_match.empty else 0
            current_stock = int(float(row["opening_stock"])) - sold_qty
            report_rows.append({
                "outlet": row_outlet,
                "product": product,
                "weekly_sales": sold_qty,
                "current_stock": current_stock,
            })

        report_df = pd.DataFrame(report_rows).sort_values(["outlet", "product"]).reset_index(drop=True)
        output_name = (
            f"weekly_report_week_{serial_to_date_string(week_start_serial).replace('/', '')}_"
            f"processed_{serial_to_date_string(current_serial).replace('/', '')}.csv"
        )
        output_path = os.path.join(self.data_dir, output_name)
        report_df.to_csv(output_path, index=False)

        mask = self.tables["weekly"]["week_start_serial"].astype(float).astype(int) == int(week_start_serial)
        self.tables["weekly"].loc[mask, "processed"] = True
        self.save()

        print(f"Weekly report created: {output_path}")
        self.display_df(report_df)

    def process_sunday_update(self):
        current_serial = self.get_current_date_serial()
        if current_serial is None:
            print("Business date has not been set.")
            return

        if get_day_name(current_serial) != "Sunday":
            print("Sunday update files should only be processed on Sunday.")
            return

        file_path = self.prompt_existing_file("Path to update CSV file: ")
        try:
            update_df = import_update_file(file_path)
        except Exception as error:
            print(f"Could not import update file: {error}")
            return

        if update_df.empty:
            print("No data found in update file.")
            return

        sunday_serial_in_file = int(update_df["sunday_serial"].iloc[0])
        if sunday_serial_in_file != current_serial:
            print(
                "Warning: the file date does not match the current business date.\n"
                f"File is for {serial_to_date_string(sunday_serial_in_file)}, "
                f"current date is {serial_to_date_string(current_serial)}."
            )
            if not self.prompt_yes_no("Do you still want to continue?", default="n"):
                print("Sunday update cancelled.")
                return

        week_start_serial = int(update_df["week_start_serial"].iloc[0])
        existing_week = self.tables["weekly"][
            self.tables["weekly"]["week_start_serial"].astype(float).astype(int) == int(week_start_serial)
        ].copy()
        if not existing_week.empty:
            print(f"Rows already exist for the week starting {serial_to_date_string(week_start_serial)}.")
            if not self.prompt_yes_no("Overwrite matching outlet/product rows from this update file?", default="n"):
                print("Sunday update cancelled.")
                return

        new_products = pd.DataFrame({"product": sorted(set(update_df["product"].astype(str).tolist()))})
        self.tables["products"] = pd.concat([self.tables["products"], new_products], ignore_index=True)

        new_week_rows = []
        update_keys = set()
        for _, row in update_df.iterrows():
            outlet = str(row["outlet"])
            product = str(row["product"])
            delivery_qty = int(row["delivery_qty"])
            previous_closing_stock = self.get_previous_week_closing_stock(outlet, product, week_start_serial)
            opening_stock = previous_closing_stock + delivery_qty
            new_week_rows.append({
                "week_start_serial": week_start_serial,
                "outlet": outlet,
                "product": product,
                "price": float(row["price"]) if not pd.isna(row["price"]) else None,
                "delivery_qty": delivery_qty,
                "opening_stock": int(opening_stock),
                "verified": False,
                "processed": False,
            })
            update_keys.add((week_start_serial, outlet, product))

        new_week_df = pd.DataFrame(new_week_rows)

        weekly = self.tables["weekly"].copy()
        if not weekly.empty:
            keep_mask = weekly.apply(
                lambda row: (int(float(row["week_start_serial"])), str(row["outlet"]), str(row["product"])) not in update_keys,
                axis=1,
            )
            weekly = weekly[keep_mask].copy()
        weekly = pd.concat([weekly, new_week_df], ignore_index=True)
        self.tables["weekly"] = weekly
        self.save()

        print(f"Sunday update processed for week starting {serial_to_date_string(week_start_serial)}.")
        self.display_df(new_week_df.sort_values(["outlet", "product"]).reset_index(drop=True))

    # menus
    def admin_menu(self, user_record):
        while True:
            print("\nIT Admin Menu ")
            print(f"Business date: {self.current_date_text()}")
            print("1. Create new system from outlet file")
            print("2. Add outlet")
            print("3. Add product")
            print("4. Create head office user")
            print("5. Reset password")
            print("6. Set business date")
            print("7. View system summary")
            print("8. View user accounts")
            print("9. Log out")

            choice = self.prompt_choice("Choice: ", [str(i) for i in range(1, 10)])

            if choice == "1":
                self.create_new_system_from_outlet()
            elif choice == "2":
                self.add_outlet()
            elif choice == "3":
                self.add_product()
            elif choice == "4":
                self.create_head_office_user()
            elif choice == "5":
                self.reset_password()
            elif choice == "6":
                self.set_business_date()
            elif choice == "7":
                self.show_system_summary()
            elif choice == "8":
                self.view_users()
            elif choice == "9":
                break

    def outlet_menu(self, user_record):
        outlet = str(user_record["outlet"])
        while True:
            print(f"\nOutlet Menu: {outlet}")
            print(f"Business date: {self.current_date_text()}")
            print("1. Add daily sales for the current date")
            print("2. Edit sales for any day in the current week")
            print("3. Verify weekly data")
            print("4. View current stock")
            print("5. View old data")
            print("6. Log out")

            choice = self.prompt_choice("Choice: ", [str(i) for i in range(1, 7)])

            if choice == "1":
                self.add_daily_sales(outlet)
            elif choice == "2":
                self.edit_current_week_sales(outlet)
            elif choice == "3":
                self.verify_week(outlet)
            elif choice == "4":
                stock_table = self.get_current_stock_table(outlet)
                self.display_df(stock_table, "No active stock data for this outlet.")
            elif choice == "5":
                self.view_old_data(outlet)
            elif choice == "6":
                break

    def head_office_menu(self, user_record):
        while True:
            print("\nHead Office Menu")
            print(f"Business date: {self.current_date_text()}")
            print("1. View data")
            print("2. Process Saturday weekly report")
            print("3. Process Sunday update file")
            print("4. Set business date")
            print("5. View system summary")
            print("6. Log out")

            choice = self.prompt_choice("Choice: ", [str(i) for i in range(1, 7)])

            if choice == "1":
                self.view_head_office_data()
            elif choice == "2":
                self.process_saturday_report()
            elif choice == "3":
                self.process_sunday_update()
            elif choice == "4":
                self.set_business_date()
            elif choice == "5":
                self.show_system_summary()
            elif choice == "6":
                break

    def run(self):
        print("Pandas Coursework Sales System")
        print(f"Data files are stored in: {os.path.abspath(self.data_dir)}")
        while True:
            user_record = self.login()
            if user_record is None:
                again = self.prompt_yes_no("Try again?", default="y")
                if not again:
                    break
                continue

            role = str(user_record["role"]).strip().lower()
            if role == "admin":
                self.admin_menu(user_record)
            elif role == "outlet":
                self.outlet_menu(user_record)
            elif role == "headoffice":
                self.head_office_menu(user_record)
            else:
                print("Unknown role. Please contact IT administrator.")

            again = self.prompt_yes_no("Return to login screen?", default="y")
            if not again:
                break


def main():
    system = CourseworkSystem()
    system.run()


if __name__ == "__main__":
    main()
