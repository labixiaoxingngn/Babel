"""Babel Agents"""
from .hooker import HookerAgent
from .ocrey import OCREyeAgent
from .parser import ParserAgent
from .glossary import GlossaryAgent
from .translator import TranslatorAgent
from .injector import InjectorAgent
from .dubber import DubberAgent
from .qualityguard import QualityGuardAgent
from .tracer import TracerAgent
__all__ = ["HookerAgent","OCREyeAgent","ParserAgent","GlossaryAgent",
           "TranslatorAgent","InjectorAgent","DubberAgent",
           "QualityGuardAgent","TracerAgent"]
