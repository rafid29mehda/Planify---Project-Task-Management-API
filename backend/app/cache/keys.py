# Cache TTLs (in seconds)
TTL_USER_PROJECTS = 300       # 5 minutes
TTL_PROJECT_DETAIL = 300      # 5 minutes
TTL_TASK_COUNTS = 120         # 2 minutes


def user_projects_key(user_id: str) -> str:
    return f"USER_PROJECTS:{user_id}"


def project_detail_key(project_id: str) -> str:
    return f"PROJECT_DETAIL:{project_id}"


def project_task_counts_key(project_id: str) -> str:
    return f"PROJECT_TASK_COUNTS:{project_id}"


def refresh_token_blacklist_key(jti: str) -> str:
    return f"REFRESH_TOKEN_BLACKLIST:{jti}"
