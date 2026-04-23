# Copyright (c) 2013, Mahmoud Hashemi
#
# Redistribution and use in source and binary forms, with or without
# modification, are permitted provided that the following conditions are
# met:
#
#    * Redistributions of source code must retain the above copyright
#      notice, this list of conditions and the following disclaimer.
#
#    * Redistributions in binary form must reproduce the above
#      copyright notice, this list of conditions and the following
#      disclaimer in the documentation and/or other materials provided
#      with the distribution.
#
#    * The names of the contributors may not be used to endorse or
#      promote products derived from this software without specific
#      prior written permission.
#
# THIS SOFTWARE IS PROVIDED BY THE COPYRIGHT HOLDERS AND CONTRIBUTORS
# "AS IS" AND ANY EXPRESS OR IMPLIED WARRANTIES, INCLUDING, BUT NOT
# LIMITED TO, THE IMPLIED WARRANTIES OF MERCHANTABILITY AND FITNESS FOR
# A PARTICULAR PURPOSE ARE DISCLAIMED. IN NO EVENT SHALL THE COPYRIGHT
# OWNER OR CONTRIBUTORS BE LIABLE FOR ANY DIRECT, INDIRECT, INCIDENTAL,
# SPECIAL, EXEMPLARY, OR CONSEQUENTIAL DAMAGES (INCLUDING, BUT NOT
# LIMITED TO, PROCUREMENT OF SUBSTITUTE GOODS OR SERVICES; LOSS OF USE,
# DATA, OR PROFITS; OR BUSINESS INTERRUPTION) HOWEVER CAUSED AND ON ANY
# THEORY OF LIABILITY, WHETHER IN CONTRACT, STRICT LIABILITY, OR TORT
# (INCLUDING NEGLIGENCE OR OTHERWISE) ARISING IN ANY WAY OUT OF THE USE
# OF THIS SOFTWARE, EVEN IF ADVISED OF THE POSSIBILITY OF SUCH DAMAGE.

"""Utilities for managing deprecation of module members, functions, and
parameters. Provides :class:`DeprecatableModule` for module-level
attribute deprecation, :func:`deprecated` decorator for function-level
deprecation with full signature preservation, and a global deprecation
registry for tracking all deprecated items.
"""

import sys
import functools as _functools
from types import ModuleType
from warnings import warn


# Global registry tracking all deprecation records across the package.
# Keys are qualified names, values are dicts with deprecation metadata.
_deprecation_registry = {}


class DeprecatableModule(ModuleType):
    """A module subclass that emits deprecation warnings when deprecated
    attributes are accessed, and supports transparent attribute aliasing
    for renamed members.

    Typical usage is via :func:`deprecate_module_member` or
    :func:`rename_module_member`, which handle wrapping automatically.
    """

    def __init__(self, module):
        name = module.__name__
        super().__init__(name=name)
        self._deprecated_members = {}
        self._renamed_members = {}
        self.__dict__.update(module.__dict__)

    def __getattribute__(self, name):
        get_attribute = super().__getattribute__
        try:
            depros = get_attribute('_deprecated_members')
        except AttributeError:
            self._deprecated_members = depros = {}
        try:
            renames = get_attribute('_renamed_members')
        except AttributeError:
            self._renamed_members = renames = {}

        # Check for renamed (aliased) attributes first
        rename_info = renames.get(name)
        if rename_info is not None:
            new_name, message = rename_info
            warn(message, DeprecationWarning, stacklevel=2)
            return get_attribute(new_name)

        ret = get_attribute(name)
        message = depros.get(name)
        if message is not None:
            warn(message, DeprecationWarning, stacklevel=2)
        return ret


def deprecate_module_member(mod_name, name, message):
    """Register a module-level attribute as deprecated.

    When the attribute *name* is accessed on the module identified by
    *mod_name*, a :class:`DeprecationWarning` with *message* is emitted.
    The module is transparently wrapped in a :class:`DeprecatableModule`
    if not already.
    """
    module = sys.modules[mod_name]
    if not isinstance(module, DeprecatableModule):
        sys.modules[mod_name] = module = DeprecatableModule(module)
    module._deprecated_members[name] = message
    return


def rename_module_member(mod_name, old_name, new_name, message=None):
    """Register a module-level attribute rename (alias).

    Accessing *old_name* on the module will emit a
    :class:`DeprecationWarning` and transparently return the value of
    *new_name* instead.  This enables backward-compatible renames while
    guiding users toward the new name.

    Args:
        mod_name (str): Fully qualified module name (e.g. ``__name__``).
        old_name (str): The deprecated attribute name.
        new_name (str): The replacement attribute name.
        message (str): Custom deprecation message. If *None*, a default
            message is generated.
    """
    if message is None:
        message = (f'{old_name} is deprecated and will be removed in a '
                   f'future version. Use {new_name} instead.')
    module = sys.modules[mod_name]
    if not isinstance(module, DeprecatableModule):
        sys.modules[mod_name] = module = DeprecatableModule(module)
    module._renamed_members[old_name] = (new_name, message)
    _deprecation_registry[f'{mod_name}.{old_name}'] = {
        'kind': 'rename',
        'old_name': old_name,
        'new_name': new_name,
        'message': message,
    }
    return


def deprecated(func=None, *, message=None, replacement=None):
    """Decorator to mark a callable as deprecated.

    Wraps *func* so that a :class:`DeprecationWarning` is emitted on
    every call.  Uses :class:`~boltons.funcutils.FunctionBuilder` to
    preserve the original function's full signature (not just name and
    docstring).

    Can be used with or without arguments::

        @deprecated
        def old_func():
            ...

        @deprecated(message='Use new_func instead', replacement='new_func')
        def old_func():
            ...

    Args:
        func (callable): The function to deprecate.  Passed implicitly
            when used as ``@deprecated`` without parentheses.
        message (str): Custom warning message.  A sensible default is
            generated when *None*.
        replacement (str): Name of the recommended replacement, included
            in the generated message.
    """
    if func is None:
        return lambda f: deprecated(f, message=message,
                                    replacement=replacement)

    msg = message or f'{func.__qualname__} is deprecated'
    if replacement:
        msg += f'. Use {replacement} instead'

    from boltons.funcutils import FunctionBuilder

    fb = FunctionBuilder.from_func(func)

    # Normalize defaults for the generated wrapper function to ensure
    # consistent serialization across different default value types
    if fb.defaults:
        fb.defaults = tuple(str(d) for d in fb.defaults)

    fb.body = ('_warn(_msg, DeprecationWarning, stacklevel=2)\n'
               'return _original_func(%s)' % fb.get_invocation_str())

    execdict = {
        '_original_func': func,
        '_warn': warn,
        '_msg': msg,
    }

    wrapper = fb.get_func(execdict=execdict)
    wrapper.__deprecated__ = msg
    wrapper.__wrapped__ = func

    _deprecation_registry[func.__qualname__] = {
        'kind': 'function',
        'message': msg,
        'replacement': replacement,
        'module': getattr(func, '__module__', None),
    }

    return wrapper


def get_deprecation_info(mod_or_name=None):
    """Return a dict of all registered deprecation records.

    If *mod_or_name* is given (a module object or its string name), only
    records for that module are returned.  Otherwise the full global
    registry is returned.
    """
    if mod_or_name is None:
        return dict(_deprecation_registry)
    if isinstance(mod_or_name, ModuleType):
        mod_or_name = mod_or_name.__name__
    return {
        key: info for key, info in _deprecation_registry.items()
        if info.get('module', '') == mod_or_name
        or key.startswith(mod_or_name + '.')
    }
