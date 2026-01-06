from agent_core.modules.toolset import agent_tool

class NotificationSystem:
    @agent_tool
    def notify_user(self, message: str):
        """
        Sends a notification to the user.
        Use this to alert the user when a plan is ready or when code is ready for review.
        """
        print(f"\n[NOTIFICATION] {message}\n")
