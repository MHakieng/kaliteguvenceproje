from collections.abc import Mapping

from rest_framework import serializers

from .models import Member


class MemberSerializer(serializers.ModelSerializer):
    memberId = serializers.UUIDField(source="id", read_only=True)
    fullName = serializers.CharField(source="full_name", max_length=150)
    accountStatus = serializers.SerializerMethodField(method_name="get_account_status")

    class Meta:
        model = Member
        fields = ("memberId", "fullName", "accountStatus")

    def to_internal_value(self, data):
        if isinstance(data, Mapping):
            unexpected = data.keys() - {"fullName"}
            if unexpected:
                raise serializers.ValidationError({name: "Unknown or read-only field." for name in unexpected})
            if "fullName" not in data or not isinstance(data["fullName"], str):
                raise serializers.ValidationError({"fullName": "A text name is required."})
        return super().to_internal_value(data)

    @staticmethod
    def get_account_status(member):
        return "ACTIVE"
