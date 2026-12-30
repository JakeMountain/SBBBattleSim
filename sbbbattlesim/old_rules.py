"""
Behaviour the game has since changed, for replaying fights played before the change. A fight is simulated with the
current rules unless its players are given `old_rules`; only a tool that replays a logged fight does that (the
tracker's fight replay, when the fight doesn't come out clean under the current rules).

Only the game changing goes here: what the simulator had wrong is fixed, not kept.
"""
SHRIVEL_IS_DAMAGE = 'shrivel-is-damage'  # Shrivel's -12 Health was damage taken, so max Health stayed
JULIET_KEEPS_LENT = 'juliet-keeps-lent'  # Romeo's Juliet came back with what her board had lent her, too (TO-045)
