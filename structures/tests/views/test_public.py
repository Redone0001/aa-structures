from django.http import Http404
from django.test import RequestFactory

from allianceauth.utils.testing import NoSocketsTestCase

from structures.tests.helpers import json_response_to_dict
from structures.tests.testdata.auth import (
    EveCharacterFactory,
    UserMainFactory,
    add_character_to_user,
)
from structures.tests.testdata.factories import (
    CustomsOfficeFactory,
    OwnerFactory,
    UserMainBasicFactory,
)
from structures.views import public


class TestPublicView(NoSocketsTestCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.factory = RequestFactory()

    @classmethod
    def setUpTestData(cls):
        cls.user = UserMainBasicFactory()

    def test_should_fall_back_to_main_character_when_character_id_is_not_numeric(self):
        # given
        request = self.factory.get("/", {"character_id": "abc"})
        request.user = self.user
        # when
        response = public.public(request)
        # then
        self.assertEqual(response.status_code, 200)

    def test_both_endpoints_reject_another_users_character(self):
        other = UserMainBasicFactory().profile.main_character
        request = self.factory.get("/", {"character_id": other.character_id})
        request.user = self.user
        with self.assertRaises(Http404):
            public.public(request)
        with self.assertRaises(Http404):
            public.public_poco_list_data(request, other.character_id)

    def test_can_select_owned_alt_by_eve_id(self):
        alt = EveCharacterFactory()
        add_character_to_user(self.user, alt)
        request = self.factory.get("/", {"character_id": alt.character_id})
        request.user = self.user
        self.assertContains(public.public(request), str(alt.character_id))
        self.assertEqual(
            public.public_poco_list_data(request, alt.character_id).status_code, 200
        )

    def test_data_requires_basic_access(self):
        user = UserMainFactory()
        request = self.factory.get("/")
        request.user = user
        response = public.public_poco_list_data(
            request, user.profile.main_character.character_id
        )
        self.assertEqual(response.status_code, 302)


class TestPocoListDataView(NoSocketsTestCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.factory = RequestFactory()

    @classmethod
    def setUpTestData(cls):
        cls.user = UserMainBasicFactory()
        cls.main = cls.user.profile.main_character
        owner = OwnerFactory(are_pocos_public=True)
        cls.poco_public = CustomsOfficeFactory(
            owner=owner,
            poco_details__allow_access_with_standings=True,
            poco_details__neutral_standing_tax_rate=0.01,
        )
        cls.poco_non_public = CustomsOfficeFactory()

    def test_should_return_public_pocos_only(self):
        # given
        request = self.factory.get("/")
        request.user = self.user
        # when
        response = public.public_poco_list_data(request, self.main.character_id)
        # then
        self.assertEqual(response.status_code, 200)
        data = json_response_to_dict(response)
        structure_ids = set(data.keys())
        self.assertSetEqual(structure_ids, {self.poco_public.id})
        self.assertEqual(response.status_code, 200)
        data = json_response_to_dict(response)
        structure_ids = set(data.keys())
        self.assertSetEqual(structure_ids, {self.poco_public.id})
