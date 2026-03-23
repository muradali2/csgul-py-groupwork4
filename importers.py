"""csv import helpers"""

import os
import pandas as pd

from date_utils import date_string_to_serial, serial_to_date_string, get_day_name, get_week_start


def clean_number(value):
    """turn a cell into a number """
    if pd.isna(value):
        return None
    text = str(value).strip()
    if text == "":
        return None
    try:
        number = float(text)
        if number.is_integer():
            return int(number)
        return number
    except ValueError:
        return None


def normalise_outlet_name(outlet_name):
    """make outlet names match"""
    text = str(outlet_name).strip()
    if text.lower().startswith("outlet"):
        suffix = text[len("outlet"):].strip()
        return f"Outlet{suffix}"
    return text


def outlet_username(outlet_name):
    """outlet login name"""
    outlet_name = normalise_outlet_name(outlet_name)
    return outlet_name.lower()


def parse_update_filename(file_path):
    """get  sunday date from the update filename"""
    filename = os.path.basename(file_path)
    digits = "".join(ch for ch in filename if ch.isdigit())
    if len(digits) != 6:
        raise ValueError(f"Could not read date from update filename: {filename}")
    date_text = f"{digits[0:2]}/{digits[2:4]}/20{digits[4:6]}"
    sunday_serial = date_string_to_serial(date_text)
    return sunday_serial


def import_format1(file_path, outlet_name):
    """import the row-based outlet file"""
    outlet_name = normalise_outlet_name(outlet_name)
    raw = pd.read_csv(file_path, header=None)

    products = [str(x).strip() for x in raw.iloc[1, 1:5].tolist()]
    rows = []
    for row_index in range(2, len(raw)):
        date_text = str(raw.iloc[row_index, 0]).strip()
        if date_text == "" or date_text.lower() == "nan":
            continue

        date_serial = date_string_to_serial(date_text)
        rows.append({
            "date_serial": date_serial,
            "date_text": serial_to_date_string(date_serial),
            "day_name": get_day_name(date_serial),
            "sales": {products[i]: clean_number(raw.iloc[row_index, 1 + i]) for i in range(4)},
            "delivery": {products[i]: clean_number(raw.iloc[row_index, 5 + i]) for i in range(4)},
            "stock": {products[i]: clean_number(raw.iloc[row_index, 9 + i]) for i in range(4)},
        })

    daily_sales_records = []
    weekly_records = []

    for row in rows:
        if row["day_name"] != "Sunday":
            week_start_serial = get_week_start(row["date_serial"])
            for product in products:
                sales_qty = row["sales"][product]
                if sales_qty is None:
                    continue
                daily_sales_records.append({
                    "date_serial": row["date_serial"],
                    "week_start_serial": week_start_serial,
                    "outlet": outlet_name,
                    "product": product,
                    "sales_qty": int(sales_qty),
                })

    # sunday row = next week
    for row in rows:
        if row["day_name"] != "Sunday":
            continue

        week_start_serial = row["date_serial"] + 1
        for product in products:
            opening_stock = row["stock"][product]
            delivery_qty = row["delivery"][product]
            if opening_stock is None:
                continue
            if delivery_qty is None:
                delivery_qty = 0

            weekly_records.append({
                "week_start_serial": week_start_serial,
                "outlet": outlet_name,
                "product": product,
                "price": None,
                "delivery_qty": int(delivery_qty),
                "opening_stock": int(opening_stock),
                "verified": True,
                "processed": True,
            })

    sales_df = pd.DataFrame(daily_sales_records)
    weekly_df = pd.DataFrame(weekly_records)
    products_df = pd.DataFrame({"product": products})

    if not sales_df.empty:
        sales_df = sales_df.sort_values(["date_serial", "product"]).reset_index(drop=True)
    if not weekly_df.empty:
        weekly_df = weekly_df.sort_values(["week_start_serial", "product"]).reset_index(drop=True)

    return sales_df, weekly_df, products_df


def import_format2(file_path, outlet_name):
    """imports column-based outlet file"""
    outlet_name = normalise_outlet_name(outlet_name)
    raw = pd.read_csv(file_path, header=None)

    date_headers = raw.iloc[0, 2:].tolist()
    date_serials = [date_string_to_serial(str(x).strip()) for x in date_headers]

    products = []
    daily_sales_records = []
    weekly_records = []

    row_index = 1
    while row_index < len(raw):
        product_name = str(raw.iloc[row_index, 0]).strip()
        if product_name == "" or product_name.lower() == "nan":
            row_index += 1
            continue

        products.append(product_name)
        delivery_row = raw.iloc[row_index + 1]
        sold_row = raw.iloc[row_index + 2]
        end_row = raw.iloc[row_index + 3]

        for column_offset, date_serial in enumerate(date_serials, start=2):
            day_name = get_day_name(date_serial)
            sold_qty = clean_number(sold_row[column_offset])
            if day_name != "Sunday" and sold_qty is not None:
                daily_sales_records.append({
                    "date_serial": date_serial,
                    "week_start_serial": get_week_start(date_serial),
                    "outlet": outlet_name,
                    "product": product_name,
                    "sales_qty": int(sold_qty),
                })

            if day_name == "Sunday":
                end_stock = clean_number(end_row[column_offset])
                delivery_qty = clean_number(delivery_row[column_offset])
                if end_stock is not None:
                    if delivery_qty is None:
                        delivery_qty = 0
                    weekly_records.append({
                        "week_start_serial": date_serial + 1,
                        "outlet": outlet_name,
                        "product": product_name,
                        "price": None,
                        "delivery_qty": int(delivery_qty),
                        "opening_stock": int(end_stock),
                        "verified": True,
                        "processed": True,
                    })

        row_index += 4

    sales_df = pd.DataFrame(daily_sales_records)
    weekly_df = pd.DataFrame(weekly_records)
    products_df = pd.DataFrame({"product": sorted(set(products))})

    if not sales_df.empty:
        sales_df = sales_df.sort_values(["date_serial", "product"]).reset_index(drop=True)
    if not weekly_df.empty:
        weekly_df = weekly_df.sort_values(["week_start_serial", "product"]).reset_index(drop=True)

    return sales_df, weekly_df, products_df


def import_outlet_history(file_path, outlet_name, file_format):
    """picking the right outlet importer"""
    if str(file_format).strip() == "1":
        return import_format1(file_path, outlet_name)
    if str(file_format).strip() == "2":
        return import_format2(file_path, outlet_name)
    raise ValueError("File format must be '1' or '2'.")


def import_update_file(file_path):
    """read sunday update file"""
    raw = pd.read_csv(file_path, header=None)
    sunday_serial = parse_update_filename(file_path)
    week_start_serial = sunday_serial + 1

    outlet_columns = {}
    for column_index in range(1, raw.shape[1], 2):
        outlet_cell = raw.iloc[0, column_index]
        if pd.isna(outlet_cell) or str(outlet_cell).strip() == "":
            continue
        outlet_name = normalise_outlet_name(outlet_cell)
        outlet_columns[outlet_name] = column_index

    records = []
    for row_index in range(2, raw.shape[0]):
        product = str(raw.iloc[row_index, 0]).strip()
        if product == "" or product.lower() == "nan":
            continue
        for outlet_name, price_col in outlet_columns.items():
            price = clean_number(raw.iloc[row_index, price_col])
            delivery = clean_number(raw.iloc[row_index, price_col + 1])
            if price is None and delivery is None:
                continue
            records.append({
                "week_start_serial": week_start_serial,
                "sunday_serial": sunday_serial,
                "outlet": outlet_name,
                "product": product,
                "price": float(price) if price is not None else None,
                "delivery_qty": int(delivery) if delivery is not None else 0,
            })

    return pd.DataFrame(records)
