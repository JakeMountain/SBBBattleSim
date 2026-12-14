from sbbbattlesim.heroes import Hero


class HeroType(Hero):
    """"Your characters with Support give an additional +2/+1": added to what each Support lends while its supporter is
    on the board (action.Support), not to a Heartwood Guardian's permanent start-of-brawl stats."""
    display_name = 'Pup the Magic Dragon'
    support_bonus = (2, 1)
