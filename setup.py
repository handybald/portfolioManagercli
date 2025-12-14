#!/usr/bin/env python3
"""Setup script for Portfolio Manager CLI"""

from setuptools import setup, find_packages
import os

# Read the README file
def read_file(filename):
    filepath = os.path.join(os.path.dirname(__file__), filename)
    if os.path.exists(filepath):
        with open(filepath, 'r', encoding='utf-8') as f:
            return f.read()
    return ''

# Read requirements
def read_requirements():
    filepath = os.path.join(os.path.dirname(__file__), 'requirements.txt')
    if os.path.exists(filepath):
        with open(filepath, 'r', encoding='utf-8') as f:
            return [line.strip() for line in f if line.strip() and not line.startswith('#')]
    return []

setup(
    name='portfolio-manager-cli',
    version='1.0.0',
    author='Portfolio Manager',
    author_email='',
    description='A command-line portfolio manager with AWS S3 backup support',
    long_description=read_file('README.md'),
    long_description_content_type='text/markdown',
    url='https://github.com/yourusername/portfolioManagercli',
    packages=find_packages(),
    classifiers=[
        'Development Status :: 4 - Beta',
        'Intended Audience :: End Users/Desktop',
        'Topic :: Office/Business :: Financial :: Investment',
        'License :: OSI Approved :: MIT License',
        'Programming Language :: Python :: 3',
        'Programming Language :: Python :: 3.7',
        'Programming Language :: Python :: 3.8',
        'Programming Language :: Python :: 3.9',
        'Programming Language :: Python :: 3.10',
        'Programming Language :: Python :: 3.11',
        'Operating System :: OS Independent',
    ],
    python_requires='>=3.7',
    install_requires=read_requirements(),
    entry_points={
        'console_scripts': [
            'portfolio=portfolio_manager.__main__:main',
            'portfolio-s3=portfolio_manager.s3_helper:main',
        ],
    },
    include_package_data=True,
    zip_safe=False,
    keywords='portfolio investment stocks finance s3 aws cli',
)
