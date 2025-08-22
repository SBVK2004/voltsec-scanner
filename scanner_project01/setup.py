from setuptools import find_packages, setup


with open("requirements.txt") as f:
    requirements = f.read().splitlines()

setup(
    name="voltsec",
    version="1.0",
    author="Adarsh Pandit",
    author_email="adarshpanditdev@gmail.com",
    description="Welcome to the future of security scanning.",
    packages=find_packages(),
    install_requires=requirements,  
    include_package_data=True,
    entry_points={  
        "console_scripts": [
            "voltsec=cli.cli:voltsec"  
        ]
    },
    classifiers=[
        "Programming Language :: Python :: 3",  
        "Operating System :: OS Independent",
    ],
    python_requires=">=3.7"  
)
