# Access rules

The rules for the plan room, agreed with the project leads and the data protection officer. Where the code does something
else, the code is wrong.

## 1. People and groups

1.1 A person is staff or a guest. Guests are people from other firms: clients, contractors, students. Nobody ever turns
from one into the other. A guest whom we hire gets a new id.

1.2 A group has members, who are people, and can have other groups nested in it. A group can be nested in several others.
Groups are never nested in a circle.

1.3 Staff count in each group that they're a member of, and in each group that one of those is nested in, at any depth.
If there are several ways into a group, one is enough.

1.4 A guest counts only in the groups that they are a member of themselves. The groups that these are nested in don't
get the guest as well.

1.5 A membership can have an end, a moment. It counts until just before that moment, and no longer from the moment on.

1.6 Groups whose id begins with `unit-` are the units of the firm. The HR system keeps them ([hr-sync.md](hr-sync.md)).
Only units are nested in units. A unit itself can be nested in any other group. A project lead may put a person into a
unit for a while, or a guest.

## 2. Roles

2.1 There are three roles. A reader may read and comment, an editor may also write and delete, and an owner may also
share.

2.2 A grant gives a group or a person a role on a folder. Each has at most one grant on a folder. A new one takes the
place of the old one.

2.3 Someone who gets several roles on a folder has the one that allows most.

## 3. Folders

3.1 A folder can be in another one. It takes over all grants of the folder that it's in, and through it those from
further up.

3.2 A closed folder takes over nothing. Folders in it take over its own grants.

3.3 A grant on a folder never takes away what comes from further up.

## 4. When a right ends

4.1 A right ends when its last reason ends. The reasons are the ways from a person to a grant: over a membership and the
nested groups, or by a grant to the person.

4.2 Every change that is made through Gatehouse counts from the next question on, whoever asks and whatever was asked
before. That goes for joining and leaving, nesting and un-nesting, deleting a group, grants, closing, suspending and for
all that an HR export brings. It goes for rights that end and for rights that begin.

4.3 A deleted group is gone with its memberships, its nestings and its grants. What was nested in it stays, but isn't in
the groups above it any more, unless there is another way.

4.4 A suspended person keeps their memberships and has no role on any folder until they are reinstated.
