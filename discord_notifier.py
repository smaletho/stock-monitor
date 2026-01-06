import requests
from datetime import datetime
import json

class DiscordNotifier:
    def __init__(self, bot_token=None, channel_id=None):
        self.bot_token = bot_token
        self.channel_id = channel_id

    def send_alert(self, message=None, embed=None):
        """
        Sends a message or embed to the configured Discord channel.
        """
        if not self.bot_token or not self.channel_id:
            return
            
        url = f"https://discord.com/api/v9/channels/{self.channel_id}/messages"
        headers = {
            "Authorization": f"Bot {self.bot_token}",
            "Content-Type": "application/json"
        }
        
        data = {}
        if message: data["content"] = message
        if embed: data["embeds"] = [embed]
        
        try:
            response = requests.post(url, headers=headers, json=data)
            if response.status_code != 200:
                print(f"Failed to send Discord alert: {response.status_code} - {response.text}")
        except Exception as e:
            print(f"Error sending Discord alert: {e}")

    def send_rich_alert(self, title, description, color, fields=None, is_simulation=False):
        """
        Constructs and sends a rich Discord embed.
        """
        if is_simulation:
            title = f"🧪 SIMULATION: {title}"

        embed = {
            "title": title,
            "description": description,
            "color": color,
            "timestamp": datetime.utcnow().isoformat(),
            "footer": {"text": "TQQQ Snap Strategy • Sniper Protocol"}
        }
        
        if fields:
            embed["fields"] = fields
            
        self.send_alert(embed=embed)
