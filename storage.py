"""csv save/load helpers"""

import os
import pandas as pd

DATA_DIR = "system_data"

USERS_COLUMNS = ["user_id", "password", "role", "outlet"]
PRODUCTS_COLUMNS = ["product"]
WEEKLY_COLUMNS = [
    "week_start_serial", "outlet", "product", "price",
    "delivery_qty", "opening_stock", "verified", "processed"
]
SALES_COLUMNS = ["date_serial", "week_start_serial", "outlet", "product", "sales_qty"]
STATE_COLUMNS = ["key", "value"]


def ensure_data_dir(data_dir=DATA_DIR):
    """make the data folder if needed"""
    os.makedirs(data_dir, exist_ok=True)


def empty_users_df():
    return pd.DataFrame(columns=USERS_COLUMNS)


def empty_products_df():
    return pd.DataFrame(columns=PRODUCTS_COLUMNS)


def empty_weekly_df():
    return pd.DataFrame(columns=WEEKLY_COLUMNS)


def empty_sales_df():
    return pd.DataFrame(columns=SALES_COLUMNS)


def empty_state_df():
    return pd.DataFrame(columns=STATE_COLUMNS)


def write_df(df, file_path):
    """write  csv"""
    df.to_csv(file_path, index=False)


def read_df(file_path, columns):
    """read a csv or return an empty df"""
    if os.path.exists(file_path):
        df = pd.read_csv(file_path)
        for column in columns:
            if column not in df.columns:
                df[column] = None
        return df[columns]
    return pd.DataFrame(columns=columns)


def load_all(data_dir=DATA_DIR):
    """load all tables"""
    ensure_data_dir(data_dir)
    return {
        "users": read_df(os.path.join(data_dir, "users.csv"), USERS_COLUMNS),
        "products": read_df(os.path.join(data_dir, "products.csv"), PRODUCTS_COLUMNS),
        "weekly": read_df(os.path.join(data_dir, "weekly_data.csv"), WEEKLY_COLUMNS),
        "sales": read_df(os.path.join(data_dir, "sales_data.csv"), SALES_COLUMNS),
        "state": read_df(os.path.join(data_dir, "state.csv"), STATE_COLUMNS),
    }


def save_all(tables, data_dir=DATA_DIR):
    """save all tables"""
    ensure_data_dir(data_dir)
    write_df(tables["users"], os.path.join(data_dir, "users.csv"))
    write_df(tables["products"], os.path.join(data_dir, "products.csv"))
    write_df(tables["weekly"], os.path.join(data_dir, "weekly_data.csv"))
    write_df(tables["sales"], os.path.join(data_dir, "sales_data.csv"))
    write_df(tables["state"], os.path.join(data_dir, "state.csv"))


def get_state_value(state_df, key, default=None):
    """get 1 state value"""
    matches = state_df[state_df["key"] == key]
    if matches.empty:
        return default
    return matches.iloc[0]["value"]


def set_state_value(state_df, key, value):
    """set  one state value"""
    matches = state_df[state_df["key"] == key]
    if matches.empty:
        new_row = pd.DataFrame([{"key": key, "value": value}])
        return pd.concat([state_df, new_row], ignore_index=True)
    state_df.loc[state_df["key"] == key, "value"] = value
    return state_df


def deduplicate_tables(tables):
    """cut dup and keep last row"""
    if not tables["products"].empty:
        tables["products"] = tables["products"].drop_duplicates(subset=["product"]).sort_values("product").reset_index(drop=True)

    if not tables["users"].empty:
        tables["users"] = tables["users"].drop_duplicates(subset=["user_id"], keep="last").reset_index(drop=True)

    if not tables["sales"].empty:
        tables["sales"] = (
            tables["sales"]
            .drop_duplicates(subset=["date_serial", "outlet", "product"], keep="last")
            .sort_values(["date_serial", "outlet", "product"])
            .reset_index(drop=True)
        )

    if not tables["weekly"].empty:
        tables["weekly"] = (
            tables["weekly"]
            .drop_duplicates(subset=["week_start_serial", "outlet", "product"], keep="last")
            .sort_values(["week_start_serial", "outlet", "product"])
            .reset_index(drop=True)
        )

    return tables
