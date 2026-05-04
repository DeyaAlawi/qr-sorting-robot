import os
from glob import glob
from setuptools import find_packages, setup

package_name = 'robot_description'

setup(
    name=package_name,
    version='0.0.0',
    packages=find_packages(exclude=['test']),
    data_files=[
        ('share/ament_index/resource_index/packages',
            ['resource/' + package_name]),
        ('share/' + package_name, ['package.xml']),
        (os.path.join('share', package_name, 'launch'), glob(os.path.join('launch', '*.launch.py'))),
        (os.path.join('share', package_name, 'urdf'), glob(os.path.join('urdf', '*'))),
        (os.path.join('share', package_name, 'config'), glob(os.path.join('config', '*'))),
        
    ],
    install_requires=['setuptools'],
    zip_safe=True,
    maintainer='deya',
    maintainer_email='deya@todo.todo',
    description='Robot description package for Pick-Scan-Place project',
    license='Apache License 2.0',
    tests_require=['pytest'],
    entry_points={
        'console_scripts': [
            'coordinator_node = robot_description.coordinator_node:main',
            'qr_detector = robot_description.qr_detector:main',
        ],
    },
)