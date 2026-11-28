"""Domain exceptions for external data clients."""


class CityNotFound(Exception):
    """No matching place was returned by the geocoder."""


class UpstreamError(Exception):
    """An external data service failed or returned an unusable response."""
