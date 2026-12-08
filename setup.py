#!/usr/bin/env python

from setuptools import find_packages, setup  # (not distutils: Python 3.12 removed it)

setup(
    name='sbbbattlesim',
    version='0.2',
    description='A Storybook Brawl Battle Simulator',
    # not the tests: installed, they became a top-level "tests" package that hides the tracker's own
    packages=find_packages(exclude=['tests', 'tests.*']),
)
