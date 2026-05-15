# Google Drive and Colab

Open a requested notebook in the Colab UI, choose a GPU runtime and run its Drive mount cell. Google authentication remains in the notebook UI. Upload `InspectAI_Colab_Source.zip` when prompted. The bootstrap verifies that archive member paths are relative before extraction. Packages and weights download in Colab only.

Persistent data lives under `MyDrive/InspectAI`. The current notebook acquires one category archive directly from MVTec and stores an archive checksum receipt. Do not use the images commercially. Read the MVTec terms before download. Resume by rerunning notebook cells after runtime restart. Runtime data is temporary, Drive checkpoints persist.
