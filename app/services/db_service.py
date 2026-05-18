from app.core.supabase import supabase


class DatabaseService:
    @staticmethod
    def list_rows(table_name: str):
        return supabase.table(table_name).select("*").execute()

    @staticmethod
    def get_row_by_id(table_name: str, row_id: str):
        return supabase.table(table_name).select("*").eq("id", row_id).execute()

    @staticmethod
    def create_row(table_name: str, data: dict):
        return supabase.table(table_name).insert(data).execute()

    @staticmethod
    def update_row(table_name: str, row_id: str, data: dict):
        return supabase.table(table_name).update(data).eq("id", row_id).execute()

    @staticmethod
    def delete_row(table_name: str, row_id: str):
        return supabase.table(table_name).delete().eq("id", row_id).execute()