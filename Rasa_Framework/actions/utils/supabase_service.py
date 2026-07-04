from Central_Gateway.utils.supabase_client import supabase


# def fetch_sheet_rows(client_id: str, generic_id: str, filters: dict):
#     query = (
#         supabase.table("client_sheet_report")
#         .select("id,data_json")
#         # .eq("client_id", client_id)
#         .eq("generic_id", generic_id)
#     )
def fetch_sheet_rows(tenant_id: str, generic_id: str, filters: dict):
    query = (
        supabase.table("client_sheet_report")
        .select("id,data_json")
        .eq("tenant_id", tenant_id)
        .eq("generic_id", generic_id)
    )

    for key, value in filters.items():
        if value is not None:
            # Handle boolean properly
            if isinstance(value, bool):
                query = query.eq(f"data_json->>{key}", str(value).lower())
            else:
                query = query.ilike(f"data_json->>{key}", str(value))

    result = query.order("id", desc=False).execute()
    return result.data or []
