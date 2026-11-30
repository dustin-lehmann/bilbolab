"""
BILBO's content for the experiment designer and viewer (widgets of the bilbolab-gui package):

  BILBO_ACTIONS         the action library, generated from BILBO's actions:
                        python -m robots.bilbo.robot.experiment.bilbo_actions
  BILBO_TEMPLATES       the experiment templates, <category>/<name>.yaml (templates saved in the designer land here)
  BILBO_VIEWER_PRESETS  plot presets of the experiment viewer
"""
import os

_HERE = os.path.dirname(os.path.abspath(__file__))

BILBO_ACTIONS = os.path.join(_HERE, 'bilbo_actions.json')
BILBO_TEMPLATES = os.path.normpath(os.path.join(_HERE, '..', '..', 'robot', 'experiment', 'experiment_templates'))
BILBO_VIEWER_PRESETS = os.path.join(_HERE, 'viewer_presets.yaml')
