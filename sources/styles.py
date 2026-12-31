"""Build menu metadata from the actual instance coordinates."""

from fontTools.otlLib.builder import buildStatTable
from fontTools.varLib.instancer import instantiateVariableFont

WIDTH = {75: 'Condensed', 87.5: 'SemiCondensed', 100: 'Normal',
         112.5: 'SemiExpanded', 125: 'Expanded'}
WEIGHT = {200: 'ExtraLight', 300: 'Light', 400: 'Regular', 500: 'Medium',
          600: 'SemiBold', 700: 'Bold', 800: 'ExtraBold', 900: 'Black'}


def style_name(coords):
    parts = ['Display' if coords.get('opsz') == 72 else '',
             WIDTH[coords['wdth']] if coords['wdth'] != 100 else '',
             WEIGHT[coords['wght']] if coords['wght'] != 400 else '',
             'Italic' if coords.get('ital') else '']
    return ' '.join(filter(None, parts)) or 'Regular'


def set_stat(font, mono):
    variable = 'fvar' in font
    axes = []

    def axis(tag, name, values, default, link=None):
        records = []
        for value, label in values.items():
            if not variable and value != default:
                continue
            entry = dict(value=value, name=label, flags=2 if value == default else 0)
            if link and value == default:
                entry['linkedValue'] = link
            records.append(entry)
        axes.append(dict(tag=tag, name=name, ordering=len(axes), values=records))

    if not mono:
        # Ordering controls style-name composition, not fvar axis indices.
        axis('opsz', 'Optical size', {20: 'Text', 72: 'Display'} if variable
             else {0: 'Text'}, 20 if variable else 0)
    axis('wdth', 'Width', WIDTH, 100)
    axis('wght', 'Weight', WEIGHT, 400, 700)
    if not mono:
        axis('ital', 'Italic', {0: 'Roman', 1: 'Italic'}, 0, 1)
    buildStatTable(font, axes, elidedFallbackName=2, macNames=False)


def prepare_variable(font):
    axes = {a.axisTag: a for a in font['fvar'].axes}
    mono = 'opsz' not in axes
    # Merely editing fvar would map Regular onto the 200-weight outlines.
    # Transform the outlines, variation regions, avar and layout data together.
    limits = {tag: (axes[tag].minValue, value, axes[tag].maxValue)
              for tag, value in [('wght', 400), ('opsz', 20)] if tag in axes}
    instantiateVariableFont(font, limits, inplace=True, optimize=False)
    names = font['name']
    family = names.getDebugName(16)
    prefix = names.getDebugName(25)
    instances = font['fvar'].instances
    # Capture the ExtraLight names before repurposing the default's IDs 6/17.
    if mono:
        for instance in instances:
            if instance.subfamilyNameID == 17:
                instance.subfamilyNameID = names.addName('ExtraLight', [(3, 1, 0x409)])
                instance.postscriptNameID = names.addName(prefix + '-ExtraLight', [(3, 1, 0x409)])
    for key, value in {1: family, 2: 'Regular', 4: family, 6: prefix + '-Regular',
                       16: family, 17: 'Regular',
                       3: names.getDebugName(3).rsplit(';', 1)[0] + ';' + prefix + '-Regular'}.items():
        names.setName(value, key, 3, 1, 0x409)
    for instance in instances:
        label = style_name(instance.coordinates)
        if label == 'Regular':
            instance.subfamilyNameID, instance.postscriptNameID = 2, 6
        elif names.getDebugName(instance.subfamilyNameID) != label:
            instance.subfamilyNameID = names.findMultilingualName({'en': label}, mac=False)
        # Preserve existing Mono PS IDs for documents using the old width aliases.
        if not mono:
            ps = prefix + '-' + label.replace(' ', '')
            instance.postscriptNameID = names.findMultilingualName({'en': ps}, mac=False)
        if None in (instance.subfamilyNameID, instance.postscriptNameID):
            raise ValueError(f'Missing instance name: {label}')
    instances.sort(key=lambda inst: tuple(inst.coordinates.get(k, 0)
                                          for k in ('opsz', 'wdth', 'wght', 'ital')))
    set_stat(font, mono)
