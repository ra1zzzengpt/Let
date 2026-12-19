"""Original 16px line glyphs. No platform or font assets."""
FOLDER = 'M2 4Q2 3 3 3H6L8 5H13Q14 5 14 6V12Q14 13 13 13H3Q2 13 2 12Z'
PATHS = {
    'folder': FOLDER,
    'folder-code': FOLDER + 'M7 7L5 9L7 11M9 7L11 9L9 11',
    'folder-git': FOLDER + 'M6 7V11M6 10Q10 10 10 7',
    'folder-test': FOLDER + 'M5.5 9L7.5 11L11 7',
    'folder-assets': FOLDER + 'M4.5 11L7 8L9 10L10.5 8.5L12 10',
    'folder-build': FOLDER + 'M8 11V7M6 9L8 7L10 9',
    'file': 'M4 2H9L13 6V14H4ZM9 2V6H13M6 9H10M6 11.5H9',
    'cpp': 'M7 4Q2 3 2 8T7 12M8 8H10.5M9.25 6.75V9.25M12 8H14.5M13.25 6.75V9.25',
    'c': 'M12 4C8 0 3 3 3 8S8 16 12 12',
    'rust': 'M4 13V3H9Q12 3 12 6T9 9H4M8 9L12 13M2 6H4M2 10H4',
    'kotlin': 'M3 2V14M13 2L5 8L13 14M8 2L3 6',
    'java': 'M2 6H11V10Q11 13 7 13H6Q2 13 2 10ZM11 7H13Q16 10 11 11M5 4L6 2M8 4L9 2',
    'python': 'M3 13V3H8Q12 3 12 6T8 9H3M8 6H8.2M9 11V12Q12 15 14 11',
    'js': 'M6 4V10Q6 14 2 11M14 5C8 1 7 8 11 8S14 15 9 11',
    'ts': 'M1 4H7M4 4V12M14 5C8 1 7 8 11 8S14 15 9 11',
    'style': 'M2 6H14M2 10H14M7 2L4 14M12 2L9 14',
    'markup': 'M5 4L1.5 8L5 12M11 4L14.5 8L11 12M9 2L7 14',
    'code': 'M6 4L2 8L6 12M10 4L14 8L10 12',
    'terminal': 'M2 4L6 8L2 12M8 12H14',
    'braces': 'M6 2Q4 2 4 5T2 8Q4 8 4 11T6 14M10 2Q12 2 12 5T14 8Q12 8 12 11T10 14',
    'database': 'M3 5C3 1 13 1 13 5S3 9 3 5V11C3 15 13 15 13 11V5M3 8C3 12 13 12 13 8',
    'image': 'M2 3H14V13H2ZM2 11L6 7L9 10L11 8L14 11M10 5.5H10.3',
    'music': 'M6 11V4L13 2V10M6 11A2 2 0 1 1 5.99 10.9M13 10A2 2 0 1 1 12.99 9.9',
    'movie': 'M2 3H14V13H2ZM6.5 5.5V10.5L11 8Z',
    'archive': 'M2 3H14V6H2ZM3 6V13H13V6M6 9H10',
    'markdown': 'M2 12V4L5 8L8 4V12M12 4V12M10 10L12 12L14 10',
    'settings': 'M2 5H5M9 5H14M2 11H8M12 11H14M5 3V7H9V3ZM8 9V13H12V9Z',
    'lock': 'M3 7H13V14H3ZM5 7V5C5 1 11 1 11 5V7M8 10V11',
    'license': 'M8 2L13 4V8Q13 12 8 14Q3 12 3 8V4ZM6 8L7.5 9.5L10.5 6.5',
    'build': 'M3 13L10 6M6 4L8 2L14 8L12 10Z',
    'container': 'M2 5L8 2L14 5V11L8 14L2 11ZM2 5L8 8L14 5M8 8V14M5 3.5L11 6.5',
    'branch': 'M4 5V11M4 10Q12 10 12 5M4 5A1.5 1.5 0 1 1 4.1 5M12 5A1.5 1.5 0 1 1 12.1 5M4 11A1.5 1.5 0 1 0 4.1 11',
}


def assets():
    return {f'icons/{name}{suffix}.svg': (f'<svg xmlns="http://www.w3.org/2000/svg" width="16" height="16" viewBox="0 0 16 16">'
            f'<path fill="none" stroke="{color}" stroke-width="1.4" stroke-linejoin="round" stroke-linecap="round" d="{d}"/></svg>').encode()
            for name, d in PATHS.items() for suffix, color in [('', '#464646'), ('_dark', '#D6D6D6')]}
