"""Small Auth fixtures exercising the installed version's real models and signals."""

import factory

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Permission
from esi.models import Scope, Token

from allianceauth.eveonline.models import (
    EveAllianceInfo,
    EveCharacter,
    EveCorporationInfo,
)


class EveAllianceInfoFactory(factory.django.DjangoModelFactory):
    class Meta:
        model = EveAllianceInfo
        django_get_or_create = ("alliance_id",)

    alliance_id = factory.Sequence(lambda n: 99_000_001 + n)
    alliance_name = factory.Sequence(lambda n: f"Alliance {n}")
    alliance_ticker = factory.Sequence(lambda n: f"A{n}")
    executor_corp_id = 0


class EveCorporationInfoFactory(factory.django.DjangoModelFactory):
    class Meta:
        model = EveCorporationInfo
        django_get_or_create = ("corporation_id",)

    class Params:
        create_alliance = True

    corporation_id = factory.Sequence(lambda n: 98_000_001 + n)
    corporation_name = factory.Sequence(lambda n: f"Corporation {n}")
    corporation_ticker = factory.Sequence(lambda n: f"C{n}")
    member_count = 10
    alliance = factory.Maybe(
        "create_alliance",
        yes_declaration=factory.SubFactory(
            EveAllianceInfoFactory,
            executor_corp_id=factory.SelfAttribute("..corporation_id"),
        ),
        no_declaration=None,
    )


class EveCharacterFactory(factory.django.DjangoModelFactory):
    class Meta:
        model = EveCharacter
        django_get_or_create = ("character_id",)
        exclude = ("corporation",)

    character_id = factory.Sequence(lambda n: 90_000_001 + n)
    character_name = factory.Sequence(lambda n: f"Pilot {n}")
    corporation = factory.SubFactory(EveCorporationInfoFactory)
    corporation_id = factory.SelfAttribute("corporation.corporation_id")
    corporation_name = factory.SelfAttribute("corporation.corporation_name")
    corporation_ticker = factory.SelfAttribute("corporation.corporation_ticker")
    alliance_id = factory.SelfAttribute(
        "corporation.alliance.alliance_id", default=None
    )
    alliance_name = factory.SelfAttribute(
        "corporation.alliance.alliance_name", default=""
    )
    alliance_ticker = factory.SelfAttribute(
        "corporation.alliance.alliance_ticker", default=""
    )


def add_character_to_user(user, character, is_main=False, scopes=None):
    token = Token.objects.create(
        user=user,
        character_id=character.character_id,
        character_name=character.character_name,
        character_owner_hash=f"owner-{character.character_id:022}",
        token_type="Character",
        access_token="access_token",
        refresh_token="refresh_token",
    )
    for name in scopes or ["publicData"]:
        token.scopes.add(Scope.objects.get_or_create(name=name)[0])
    if is_main:
        user.profile.main_character = character
        user.profile.save()
    return character.character_ownership


class UserFactory(factory.django.DjangoModelFactory):
    class Meta:
        model = get_user_model()
        skip_postgeneration_save = True

    username = factory.Sequence(lambda n: f"pilot_{n}")
    email = factory.LazyAttribute(lambda obj: f"{obj.username}@example.com")

    @factory.post_generation
    def permissions(self, create, extracted, **kwargs):
        if create:
            for name in extracted or ():
                label, code = name.split(".")
                self.user_permissions.add(
                    Permission.objects.get(content_type__app_label=label, codename=code)
                )


class UserMainFactory(UserFactory):
    @factory.post_generation
    def main_character(self, create, extracted, **kwargs):
        if create:
            add_character_to_user(
                self,
                kwargs.get("character") or EveCharacterFactory(),
                is_main=True,
                scopes=kwargs.get("scopes"),
            )
