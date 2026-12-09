import os
from glob import glob
from setuptools import find_packages, setup

package_name = 'hik_vision_system'

setup(
    name=package_name,
    version='0.0.0',
    packages=find_packages(exclude=['test']),
    data_files=[
        ('share/ament_index/resource_index/packages',
            ['resource/' + package_name]),
        ('share/' + package_name, ['package.xml']),
        (os.path.join('share', package_name, 'launch'),
            glob('launch/*.launch.py')),
        (os.path.join('share', package_name, 'config'),
            glob('config/*.yaml')),
    ],
    install_requires=['setuptools'],
    zip_safe=True,
    maintainer='bqaihg',
    maintainer_email='1617461563@qq.com',
    description='Hikrobot camera vision integration and runtime monitoring',

    license='Apache-2.0',
    extras_require={
        'test': [
            'pytest',
        ],
    },
    entry_points={
        'console_scripts': [
            'hik_camera_node = hik_vision_system.hik_camera_node:main',
            'vision_processor_node = hik_vision_system.vision_processor_node:main',
            'vision_monitor_node = hik_vision_system.vision_monitor_node:main',
        ],
    },
)
