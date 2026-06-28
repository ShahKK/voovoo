# Power BI Row-Level Security (RLS)

Demonstrates restricting users to data for their own region.

## Static role (per-region)

1. *Modeling → Manage roles → Create.*
2. Name it `RLS_EMEA`.
3. On `dim_account`, set the DAX filter:

   ```DAX
   [region] = "EMEA"
   ```

Because every fact is filtered from `dim_account` (single-direction relationships),
restricting the dimension cascades to `fct_arr_snapshot`, `fct_invoices`, and
`fct_subscription_events` automatically.

## Dynamic role (data-driven, recommended)

A single role that resolves the viewer's region from a mapping table — scales
without one role per region.

1. Add a `user_region_map` table (`user_email`, `region`) to the model.
2. Create role `RLS_Dynamic` with this filter on `dim_account`:

   ```DAX
   [region] =
   LOOKUPVALUE (
       user_region_map[region],
       user_region_map[user_email], USERPRINCIPALNAME ()
   )
   ```

## Testing
- *Modeling → View as → select the role* (and a UPN for the dynamic role).
- Confirm ARR totals drop to just the permitted region.

## Publishing
After publishing to the Power BI Service, assign members to the role under
*Dataset → Security*. RLS applies to Viewer-role users; it does **not** restrict
Edit/Admin members.
