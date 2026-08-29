# EPTS Commission / OR HTML System

This system treats `723100 EPTS MANSION SDN BHD` as the master and lets you search an agent by name or code in an HTML page.

It is built for this workflow:

1. You send the EPTS master list for a month.
2. You send updated agent commission statements from time to time.
3. The system matches the master list against each agent's client list.
4. You search the agent by code or name.
5. The system shows a printable statement form or credit form for that agent.

## Main rules

1. `723100` is the EPTS master.
2. Agent `AGENT'S STATEMENT OF ACCOUNT` files are used to identify:
   - the agent's client list
   - policy number to customer name mapping
   - personal commission rows
3. EPTS `OVERRIDING COMMISSION DETAILS` files are used to identify:
   - `personal_or`
   - `direct_or`
   - `indirect_or`
4. `renewal` is currently treated as `Premium Year > 1`.
5. Master-list OR rows are assigned by `policy no. + agent code`, then matched back to customer names from the agent statement when available.

## Main files

- `index.html`
  - the HTML portal you can open directly
- `portal.html`
  - the live portal page used by the local update server
- `app.js`
  - search and rendering logic for statement form and credit form
- `styles.css`
  - screen and print layout
- `run_epts_commission_system.py`
  - parses uploaded PDFs into structured output files
- `build_html_portal.py`
  - converts the structured output into browser-ready data
- `refresh_epts_html_system.py`
  - runs both scripts in one step
- `portal_server.py`
  - local portal server with upload and refresh endpoints
- `bootstrap_source_documents.py`
  - copies existing PDFs into managed source folders

## Output files

The `output` folder contains the parsed data and the HTML portal data file:

- `agent_commission_details.csv`
- `agent_or_summary_lines.csv`
- `customer_master_map.csv`
- `epts_master_or_details.csv`
- `personal_and_renewal_view.csv`
- `monthly_agent_rollup.csv`
- `agent_lookup_data.js`

The `source_documents` folder is where managed source PDFs live:

- `source_documents/master_lists`
- `source_documents/agent_statements`

## Refresh the system

If you want to rebuild everything after new PDFs are added:

```bash
python3 epts_commission_system/refresh_epts_html_system.py
```

## Open the HTML system

Open:

- `epts_commission_system/index.html`
- or use the live local portal server and open `http://localhost:8000/`

Then:

1. type an agent name or code
2. choose the month range:
   - `Latest 1 month`
   - `Latest 2 months`
   - `Latest 3 months`
   - `Whole year`
   - `Custom months`
3. if needed, tick your own custom months
4. choose one or more `Commission type` options:
   - `Personal commission`
   - `Renewal commission`
   - `Overriding`
   - `Renewal overriding`
5. choose `Statement form` or `Credit form`
6. print or save as PDF

## Commission type meanings

- `Personal commission`
  - non-renewal commission rows from the agent statement
- `Renewal commission`
  - commission rows matched to premium year above 1
  - the portal shows the matched premium year as a renewal year reference
- `Overriding`
  - non-renewal overriding rows only
- `Renewal overriding`
  - overriding rows where premium year is above 1
- `All`
  - shows everything together

## Update source documents

The portal now has a `Source document update` section.

You can:

1. upload new `EPTS Mansion Sdn Bhd master list` PDF files
2. upload new `Agent monthly commission statement` PDF files
3. click `Refresh report data`

After refresh, the portal rebuilds the report from the managed source folders and uses the new files for search and reporting.

## Current limitations

1. EPTS `personal_or` rows belong to the master account and may not always have a matched customer name.
2. Renewal logic is still based on `Premium Year > 1`.
3. If later you want separate views for:
   - all writing
   - commission only
   - personal only
   - customer-by-customer full commission breakdown

   this system can be extended without rebuilding from zero.
