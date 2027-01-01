# Copyright 2019 The Kapitan Authors
# SPDX-FileCopyrightText: 2020 The Kapitan Authors <kapitan-admins@googlegroups.com>
#
# SPDX-License-Identifier: Apache-2.0

"kapitan error classes"


class KapitanError(Exception):
    """generic kapitan error"""


class CompileError(KapitanError):
    """compile error"""


class InventoryError(KapitanError):
    """inventory error"""


class InventoryValidationError(InventoryError):
    """inventory validation error"""


class InvalidTargetError(InventoryError):
    """inventory validation error"""


class SecretError(KapitanError):
    """secrets error"""


class RefError(KapitanError):
    """ref error"""


class RefBackendError(KapitanError):
    """ref backend error"""


class RefFromFuncError(KapitanError):
    """ref from func error"""


class RefHashMismatchError(KapitanError):
    """ref has mismatch error"""


class HelmBindingUnavailableError(KapitanError):
    """helm input is used when the binding is not available"""


class HelmFetchingError(KapitanError):
    pass


class HelmTemplateError(KapitanError):
    pass


class GitSubdirNotFoundError(KapitanError):
    """git dependency subdir not found error"""


class GitFetchingError(KapitanError):
    """repo not found and/or permission error"""


class RequestUnsuccessfulError(KapitanError):
    """request error"""


class KubernetesManifestValidationError(KapitanError):
    """kubernetes manifest schema validation error"""


class KustomizeTemplateError(KapitanError):
    """Raised when kustomize template fails."""


class ExternalInputError(KapitanError):
    """Raised when an external input command fails or cannot be run."""


class CuelangTemplateError(KapitanError):
    """Raised when cuelang template fails."""


class OCIFetchingError(KapitanError):
    """Raised when fetching an OCI artifact fails."""


class PathTraversalError(KapitanError):
    """Raised when a file accessor resolves a path outside its search paths."""


class UnsafeArchiveError(KapitanError):
    """Raised when an archive member would be extracted outside its target directory."""
