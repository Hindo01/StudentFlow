"""Centralisation des conventions de nommage des cles Redis.

Toutes les cles suivent la convention `entite:identifiant` ou `entite:identifiant:relation`
afin d'eviter les collisions et de faciliter l'inspection pedagogique dans Redis.
"""


class RedisKeys:
    """Fabrique statique pour toutes les cles Redis de StudentFlow."""

    # --- Compteurs auto-incrementes (Strings) ---
    SEQ_USER = "seq:user"
    SEQ_PROJECT = "seq:project"
    SEQ_INVITATION = "seq:invitation"
    SEQ_TASK = "seq:task"
    SEQ_COMMENT = "seq:comment"
    SEQ_NOTIFICATION = "seq:notification"

    # --- Utilisateurs & Authentification ---
    USERS_ALL = "users:all"

    @staticmethod
    def user(user_id: str) -> str:
        return f"user:{user_id}"

    @staticmethod
    def user_email_index(email: str) -> str:
        return f"index:user:email:{email.strip().lower()}"

    @staticmethod
    def user_username_index(username: str) -> str:
        return f"index:user:username:{username.strip().lower()}"

    @staticmethod
    def session(session_token: str) -> str:
        return f"session:{session_token}"

    # --- Projets & Membres ---
    @staticmethod
    def project(project_id: str) -> str:
        return f"project:{project_id}"

    @staticmethod
    def project_members(project_id: str) -> str:
        return f"project:{project_id}:members"

    @staticmethod
    def user_projects(user_id: str) -> str:
        return f"user:{user_id}:projects"

    @staticmethod
    def project_activity(project_id: str) -> str:
        return f"project:{project_id}:activity"

    # --- Invitations ---
    @staticmethod
    def invitation(invitation_id: str) -> str:
        return f"invitation:{invitation_id}"

    @staticmethod
    def project_invitations(project_id: str) -> str:
        return f"project:{project_id}:invitations"

    @staticmethod
    def project_pending_emails(project_id: str) -> str:
        return f"project:{project_id}:pending_emails"

    @staticmethod
    def user_invitations_received(user_id: str) -> str:
        return f"user:{user_id}:invitations:received"

    @staticmethod
    def user_invitations_sent(user_id: str) -> str:
        return f"user:{user_id}:invitations:sent"

    # --- Taches ---
    @staticmethod
    def task(task_id: str) -> str:
        return f"task:{task_id}"

    @staticmethod
    def project_tasks(project_id: str) -> str:
        return f"project:{project_id}:tasks"

    @staticmethod
    def project_deadlines(project_id: str) -> str:
        return f"project:{project_id}:deadlines"

    @staticmethod
    def task_assignees(task_id: str) -> str:
        return f"task:{task_id}:assignees"

    @staticmethod
    def user_tasks(user_id: str) -> str:
        return f"user:{user_id}:tasks"

    @staticmethod
    def user_deadlines(user_id: str) -> str:
        return f"user:{user_id}:deadlines"

    # --- Commentaires ---
    @staticmethod
    def comment(comment_id: str) -> str:
        return f"comment:{comment_id}"

    @staticmethod
    def task_comments(task_id: str) -> str:
        return f"task:{task_id}:comments"

    # --- Notifications ---
    @staticmethod
    def notification(notification_id: str) -> str:
        return f"notification:{notification_id}"

    @staticmethod
    def user_notifications(user_id: str) -> str:
        return f"user:{user_id}:notifications"

    @staticmethod
    def user_notifications_unread(user_id: str) -> str:
        return f"user:{user_id}:notifications:unread"
