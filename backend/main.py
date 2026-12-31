"""Minecraft launcher v2 backend entry point."""
from hanafubuki_sdk import HostClient
from mc_launcher.transport import MinecraftApp

if __name__ == "__main__":
    MinecraftApp(HostClient.from_env()).run()
