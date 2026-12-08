from setuptools import setup

setup(
    name="roboinspect_perception",
    version="0.1.0",
    packages=["roboinspect_perception"],
    data_files=[("share/ament_index/resource_index/packages", ["resource/roboinspect_perception"]),
                ("share/roboinspect_perception/launch", ["launch/cell.launch.py"]),
                ("share/roboinspect_perception", ["package.xml"])],
    install_requires=["setuptools"],
    entry_points={"console_scripts": [
        "perception = roboinspect_perception.perception_node:main",
        "picker = roboinspect_perception.picker_node:main",
        "spawner = roboinspect_perception.spawner_node:main",
        "bridge = roboinspect_perception.bridge_node:main",
        "dataset = roboinspect_perception.dataset_node:main",
    ]},
)
