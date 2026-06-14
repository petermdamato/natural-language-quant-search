def shift_geos(geography, direction='down'):
    if direction == 'down':
        return {
            'national': 'state',
            'state': 'county',
            'place': 'tract',
            'county': 'tract',
            'tract': 'tract',
            'zcta': 'zcta',
            'zip code': 'zip code',
        }.get(geography, geography)
    else:
        return {
            'national': 'national',
            'state': 'national',
            'county': 'state',
            'tract': 'place',
            'place': 'county',
            'zcta': 'place',
            'zip code': 'place',
        }.get(geography, geography)