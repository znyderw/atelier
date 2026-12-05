"""Still images shown while a scene is off."""
from pathlib import Path

from atelier.core import AtelierError, IMAGE_EXT, read_json


def still_path(cache, project):
    return Path(cache) / 'scene-stills' / f'{Path(project).name}.png'


def still_for(cache, project):
    capture = still_path(cache, project)
    try:
        if capture.is_file() and capture.stat().st_size > 0:
            return capture
    except OSError:
        pass
    project = Path(project).resolve()
    data = read_json(project / 'project.json')
    if not isinstance(data, dict):
        raise AtelierError('Projeto sem project.json válido.')
    preview = (project / str(data.get('preview', 'preview.jpg'))).resolve()
    if (not preview.is_relative_to(project) or not preview.is_file()
            or preview.suffix.lower() not in IMAGE_EXT):
        raise AtelierError('Pré-visualização do projeto inválida.')
    return preview
