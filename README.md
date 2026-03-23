## files
- `main.py` - menus and  main logic
- `date_utils.py` - serial date helpers
- `importers.py` - reads the outlet/update csv files
- `storage.py` - save/load helpers
- `system_data/` - gets made automatically

## login
- `ITAdmin`
- `Admin`

make the outlet and head office users from the admin menu

## run
```bash
python3 main.py
```

## quick test
1. log in with `ITAdmin` / `Admin`
2. create the system from `data for outlet1.csv` using format `1`
3. add `data for outlet2.csv` using format `2`
4. make a head office user
5. set the business date to `04/01/2026`
6. process `update040126.csv` as head office
7. move to `05/01/2026` and add sales
8. on saturday, verify both outlets and run weekly report

##notes
- `sales_data.csv` = one row per outlet/product/day
- `weekly_data.csv` = one row per outlet/product/week
- weeks start on monday
- sunday update files make the next active week
- saturday processing makes the report and locks the week
- dates are manual serial dates, not system dates