{
 "cells": [
  {
   "cell_type": "code",
   "execution_count": 1,
   "id": "323e02d1-2fd2-4c12-a32b-0ace27a98de0",
   "metadata": {},
   "outputs": [
    {
     "name": "stdout",
     "output_type": "stream",
     "text": [
      "=============================================\n",
      "       VISIONLAB ENVIRONMENT CHECK\n",
      "=============================================\n",
      "Python Version: 3.13.11 | packaged by conda-forge | (main, Dec  6 2025, 11:24:03) [GCC 14.3.0]\n",
      "Python Executable: /opt/conda/bin/python\n",
      "Operating System: Linux\n",
      "Platform: Linux-6.8.0-139-generic-x86_64-with-glibc2.39\n",
      "\n",
      "Project Directory: /home/jovyan/vault/AI_vision/visionlab/VisionLab\n",
      "\n",
      "Environment check completed!\n"
     ]
    }
   ],
   "source": [
    "import sys\n",
    "import platform\n",
    "from pathlib import Path\n",
    "\n",
    "print(\"=\" * 45)\n",
    "print(\"       VISIONLAB ENVIRONMENT CHECK\")\n",
    "print(\"=\" * 45)\n",
    "\n",
    "print(\"Python Version:\", sys.version)\n",
    "print(\"Python Executable:\", sys.executable)\n",
    "print(\"Operating System:\", platform.system())\n",
    "print(\"Platform:\", platform.platform())\n",
    "\n",
    "PROJECT = Path.cwd() / \"VisionLab\"\n",
    "\n",
    "print(\"\\nProject Directory:\", PROJECT)\n",
    "\n",
    "print(\"\\nEnvironment check completed!\")"
   ]
  },
  {
   "cell_type": "code",
   "execution_count": 3,
   "id": "b5175dcc-85eb-4e6c-aaad-1f1d8709fcfb",
   "metadata": {},
   "outputs": [
    {
     "name": "stdout",
     "output_type": "stream",
     "text": [
      "Created: app\n",
      "Created: frontend\n",
      "Created: data/uploads\n",
      "Created: data/dataset/images\n",
      "Created: data/annotations\n",
      "Created: data/database\n",
      "Created: models\n",
      "Created: evaluation/results\n",
      "Created: tests\n",
      "\n",
      "=============================================\n",
      "VISIONLAB PROJECT STRUCTURE CREATED\n",
      "=============================================\n",
      "Project location: /home/jovyan/vault/AI_vision/visionlab\n"
     ]
    }
   ],
   "source": [
    "from pathlib import Path\n",
    "\n",
    "# Main project directory\n",
    "BASE_DIR = Path.cwd()\n",
    "\n",
    "# Project folders\n",
    "folders = [\n",
    "    \"app\",\n",
    "    \"frontend\",\n",
    "    \"data/uploads\",\n",
    "    \"data/dataset/images\",\n",
    "    \"data/annotations\",\n",
    "    \"data/database\",\n",
    "    \"models\",\n",
    "    \"evaluation/results\",\n",
    "    \"tests\"\n",
    "]\n",
    "\n",
    "# Create folders\n",
    "for folder in folders:\n",
    "    folder_path = BASE_DIR / folder\n",
    "    folder_path.mkdir(parents=True, exist_ok=True)\n",
    "    print(f\"Created: {folder}\")\n",
    "\n",
    "# Create Python package file\n",
    "(BASE_DIR / \"app\" / \"__init__.py\").touch(exist_ok=True)\n",
    "\n",
    "print(\"\\n\" + \"=\" * 45)\n",
    "print(\"VISIONLAB PROJECT STRUCTURE CREATED\")\n",
    "print(\"=\" * 45)\n",
    "\n",
    "print(\"Project location:\", BASE_DIR)"
   ]
  },
  {
   "cell_type": "code",
   "execution_count": null,
   "id": "76262876-3f3d-4597-85b2-aee447807461",
   "metadata": {},
   "outputs": [],
   "source": []
  }
 ],
 "metadata": {
  "kernelspec": {
   "display_name": "Python 3 (ipykernel)",
   "language": "python",
   "name": "python3"
  },
  "language_info": {
   "codemirror_mode": {
    "name": "ipython",
    "version": 3
   },
   "file_extension": ".py",
   "mimetype": "text/x-python",
   "name": "python",
   "nbconvert_exporter": "python",
   "pygments_lexer": "ipython3",
   "version": "3.13.11"
  }
 },
 "nbformat": 4,
 "nbformat_minor": 5
}
