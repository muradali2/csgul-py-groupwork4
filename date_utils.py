"""MAnual date helpers using serial ints"""

MONTH_LENGTHS = {
    2025: [31, 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31],
    2026: [31, 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31],
}

DAY_NAMES = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]


def is_leap_year(year):
    return year % 400 == 0 or (year % 4 == 0 and year % 100 != 0)


def month_lengths_for_year(year):
    """month lengths for the year"""
    if year in MONTH_LENGTHS:
        return MONTH_LENGTHS[year][:]
    lengths = [31, 28 + int(is_leap_year(year)), 31, 30, 31, 30, 31, 31, 30, 31, 30, 31]
    return lengths


def date_string_to_serial(date_text):
    """turn dd/mm/yyyy into a serial"""
    date_text = str(date_text).strip()
    parts = date_text.split("/")
    if len(parts) != 3:
        raise ValueError(f"Invalid date format: {date_text}")

    day = int(parts[0])
    month = int(parts[1])
    year = int(parts[2])
    if year < 100:
        year += 2000

    if year < 2025:
        raise ValueError("Dates before 2025 are not supported in this coursework helper.")
    if month < 1 or month > 12:
        raise ValueError(f"Invalid month in date: {date_text}")

    month_lengths = month_lengths_for_year(year)
    max_day = month_lengths[month - 1]
    if day < 1 or day > max_day:
        raise ValueError(f"Invalid day in date: {date_text}")

    serial = 0
    for current_year in range(2025, year):
        serial += sum(month_lengths_for_year(current_year))
    for current_month in range(1, month):
        serial += month_lengths[current_month - 1]
    serial += day
    return serial


def serial_to_date_string(serial):
    """turn a serial back into dd/mm/yyyy."""
    serial = int(serial)
    if serial < 1:
        raise ValueError("Serial dates must be at least 1.")

    remaining = serial
    year = 2025
    while True:
        year_days = sum(month_lengths_for_year(year))
        if remaining > year_days:
            remaining -= year_days
            year += 1
        else:
            break

    month_lengths = month_lengths_for_year(year)
    month = 1
    while remaining > month_lengths[month - 1]:
        remaining -= month_lengths[month - 1]
        month += 1

    day = remaining
    return f"{day:02d}/{month:02d}/{year}"


def add_days(serial, days):

    return int(serial) + int(days)


def get_day_name(serial):

    monday_reference = date_string_to_serial("06/10/2025")
    index = (int(serial) - monday_reference) % 7
    return DAY_NAMES[index]


def get_week_start(serial):

    current = int(serial)
    while get_day_name(current) != "Monday":
        current -= 1
    return current


def previous_sunday_for_week(week_start_serial):

    return int(week_start_serial) - 1


def next_sunday_for_week(week_start_serial):
    return int(week_start_serial) + 6


def ensure_date_string(text):
    serial = date_string_to_serial(text)
    return serial_to_date_string(serial)
