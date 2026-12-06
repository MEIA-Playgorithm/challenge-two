import { Badge, Button, Group, Stepper, Text } from "@mantine/core";
import type { Game } from "../../data/season";
import { formatDate } from "../../hooks/season/dates";
import useNextGame from "../../hooks/useNextGame";
import type { NextGameState } from "../../hooks/useNextGameState";
import type { Season } from "../../hooks/useSeason";
import DecideView from "./DecideView";
import EvaluateView from "./EvaluateView";
import classes from "./NextGameView.module.css";
import PredictView from "./PredictView";

// The game page of the next game: 3 strict steps, predict, decide, evaluate.
const NextGameView = ({ season, next, state, onBack }: { season: Season; next: Game; state: NextGameState; onBack: () => void }) => {
    const plan = useNextGame(season, next, state);
    // Show the real result of the game, then go back to the calendar. The next game starts at step 1.
    const onPlay = () => {
        season.playNextGame();
        state.setStep(0);
        onBack();
    };
    return (
        <>
            <Group gap="xs">
                <Button variant="light" onClick={onBack}>← Back to calendar</Button>
                <Text fw={600} size="lg">{next.home ? "vs" : "@"} {next.opponent.name}</Text>
                <Badge size="lg" variant="outline">{formatDate(next.date)}</Badge>
                <Badge size="lg" variant="light">{next.home ? "Home" : "Away"}</Badge>
                {state.step === 2 && <Button onClick={onPlay}>Play the game</Button>}
            </Group>
            <Stepper size="sm" active={state.step} onStepClick={state.setStep} classNames={{ root: classes.stepper, content: classes.content }}>
                <Stepper.Step label="1. Predict" description="ML layer. It only predicts.">
                    <PredictView plan={plan} />
                </Stepper.Step>
                <Stepper.Step label="2. Decide" description="Decision layer. It uses the predictions.">
                    <DecideView plan={plan} />
                </Stepper.Step>
                <Stepper.Step label="3. Evaluate" description="A new prediction after the decision.">
                    <EvaluateView plan={plan} />
                </Stepper.Step>
            </Stepper>
        </>
    );
};

export default NextGameView;
