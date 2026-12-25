# Copyright (C) 2026 To Nguyen Chau from NDC Team
# This file is covered by the GNU General Public License v2.0 or later.
# See the file COPYING.txt for more details.
"""ElementTree target for the bundled SymPy 1.14 presentation visitor.

No DOM emulation is installed globally. Only the three writer operations used
by the bundled visitor are adapted. Entity references produced by SymPy are
converted to Unicode before ElementTree serializes (and escapes) the tree.
"""
from html import unescape
import xml.etree.ElementTree as ET
from sympy.printing.mathml import MathMLPresentationPrinter
from sympy.printing.printer import Printer

class Element(ET.Element):
    def appendChild(self, child):
        if isinstance(child,str):
            if len(self):self[-1].tail=(self[-1].tail or '')+child
            else:self.text=(self.text or '')+child
        else:self.append(child)
        return child
    def setAttribute(self,name,value):self.set(name,str(value))

class TreeBuilder:
    createElement=staticmethod(Element)
    @staticmethod
    def createTextNode(value):return unescape(str(value))

class PresentationTreePrinter(MathMLPresentationPrinter):
    def __init__(self):
        Printer.__init__(self,{'fold_frac_powers':False})
        self.dom=TreeBuilder()
    def element(self,value):return self._print(value)

