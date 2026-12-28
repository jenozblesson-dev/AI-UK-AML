"""Where everything is. The other programs take their folders from here.

A version of UK AML is one complete folder with four parts: Source documents,
Training questions, Programs (this folder) and Trained model and results.
Nothing here points outside the version's own folder, so the whole folder can
be copied to start a new version without touching the old one.
"""
from pathlib import Path

PROGRAMS = Path(__file__).resolve().parent
VERSION = PROGRAMS.parent
DOCUMENTS_FOLDER = VERSION / "Source documents"
QUESTIONS_FOLDER = VERSION / "Training questions"
RESULTS_FOLDER = VERSION / "Trained model and results"
