"""Compatibility entry point. Restrict data acquisition to Colab."""
if __name__=="__main__":
    from google.colab import drive
    from pathlib import Path
    from inspection.dataset import acquire
    drive.mount("/content/drive")
    print(acquire("bottle",Path("/content/drive/MyDrive/InspectAI"),Path("/content")))
