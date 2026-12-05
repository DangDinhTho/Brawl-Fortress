using System.Collections;
using System.Collections.Generic;
using UnityEngine;
using BehaviorDesigner.Runtime.Tasks;
using BehaviorDesigner.Runtime;

public class FindRandomTarget : Action
{
    public SharedVector3 storeTarget;
    public SharedBool hasEnemy;

    BotResupply resupply;   // found/added at runtime: no new field to wire in the behaviour tree assets

    public override TaskStatus OnUpdate()
    {
        if(hasEnemy.Value) return TaskStatus.Failure;
        if (resupply == null)
        {
            resupply = gameObject.GetComponent<BotResupply>();
            if (resupply == null) resupply = gameObject.AddComponent<BotResupply>();
        }
        // low on health / ammo -> sometimes walk to the team's resupply locker instead of patrolling
        if (resupply.TryGetRetreatPoint(out var at))
        {
            storeTarget.Value = at;
            return TaskStatus.Success;
        }
        storeTarget.Value = MapManager.instan.GetPatrolPoint();
        return TaskStatus.Success;
    }

}
